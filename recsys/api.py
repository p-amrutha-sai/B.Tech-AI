"""FastAPI backend serving the 5-module Recommendation Platform and web frontend."""
from __future__ import annotations

from dataclasses import asdict
import json
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .auth import Account, AuthService

from .evaluation import evaluate
from .genai import PlatformCoordinatorAgent
from .models import Catalog, INDIAN_STATES, load_catalog, normalize_state
from .platform import Platform
from .rl import QPolicy, STRATEGIES
from .search import Constraints, hard_reasons
from .simulation import Simulator, train_policy, _DEFAULT_PERSONAS

ROOT = Path(__file__).resolve().parent.parent
FRONTEND_DIR = ROOT / "frontend"
RESULTS_DIR = ROOT / "results"
DOCS_DIR = ROOT / "docs"
POLICY_PATH = RESULTS_DIR / "policy.json"
EVALUATION_PATH = RESULTS_DIR / "evaluation.json"


def _load_team_members() -> list[dict]:
    team_file = DOCS_DIR / "TEAM_GUIDE.md"
    if not team_file.exists():
        return []
    members = []
    for line in team_file.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line.startswith("|") or line.startswith("| Member") or line.startswith("|---"):
            continue
        parts = [p.strip() for p in line.strip("|").split("|")]
        if len(parts) >= 3 and parts[0]:
            files = [f.replace("`", "").strip() for f in parts[2].split(",") if f.strip()]
            members.append({"name": parts[0], "responsibility": parts[1], "files": files})
    return members


def _init_catalog_with_personas() -> Catalog:
    catalog = load_catalog()
    for idx, user in enumerate(catalog.users.values()):
        style, willingness = _DEFAULT_PERSONAS[idx % len(_DEFAULT_PERSONAS)]
        user.decision_style = style
        user.exploration_willingness = willingness
    return catalog


def _load_or_train_policy() -> QPolicy:
    if POLICY_PATH.exists():
        try:
            return QPolicy.load(POLICY_PATH)
        except Exception:
            pass
    policy = train_policy(episodes=100, rounds=24, seed=7)
    policy.save(POLICY_PATH)
    return policy


class ChatRequest(BaseModel):
    user_id: str | None = None
    message: str = Field(..., min_length=1, max_length=1000)
    total_budget: float | None = Field(default=None, ge=0)
    strategy_override: Literal["popular", "personalized", "diverse", "fair", "explore"] | None = None


class FeedbackRequest(BaseModel):
    user_id: str | None = None
    item_id: str
    kind: Literal["click", "like", "purchase", "reject", "ignore", "review"]
    rating: float | None = Field(default=None, ge=0.0, le=1.0)
    gift: bool = False
    review_text: str = ""


class AuthRegisterRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=32)
    password: str = Field(..., min_length=6, max_length=128)
    name: str = Field(..., min_length=1, max_length=60)
    budget: float = Field(default=35.0, ge=0)
    region: str = Field(default="Telangana", min_length=2, max_length=48)
    declared_category: str = "books"
    allowed_categories: list[str] = Field(default_factory=list)


class AuthLoginRequest(BaseModel):
    username: str = Field(..., min_length=1, max_length=64)
    password: str = Field(..., min_length=1, max_length=128)


class AuthPasswordRequest(BaseModel):
    current_password: str = Field(..., min_length=1, max_length=128)
    new_password: str = Field(..., min_length=6, max_length=128)


class UserPatchRequest(BaseModel):
    budget: float | None = Field(default=None, ge=0)
    region: str | None = Field(default=None, min_length=2, max_length=48)
    declared_category: str | None = None
    allowed_categories: list[str] | None = None


class LLMConfigRequest(BaseModel):
    mode: Literal["auto", "gemini", "openai", "ollama", "offline"] = "auto"
    gemini_api_key: str | None = None
    gemini_model: str | None = None
    openai_api_key: str | None = None
    openai_base_url: str | None = None
    openai_model: str | None = None
    ollama_host: str | None = None
    ollama_model: str | None = None


class ArenaInitRequest(BaseModel):
    seed: int = 42
    approach: Literal["learned", "popular", "personalized", "diverse"] = "learned"
    planning: bool = True
    uncertainty: bool = True
    dynamic: bool = True


class ArenaRunRequest(BaseModel):
    seed: int = 42
    rounds: int = Field(default=24, ge=1, le=60)
    approach: Literal["learned", "popular", "personalized", "diverse"] = "learned"
    planning: bool = True
    uncertainty: bool = True
    dynamic: bool = True


class TrainRequest(BaseModel):
    episodes: int = Field(default=200, ge=10, le=500)
    rounds: int = Field(default=24, ge=4, le=48)
    seed: int = 7


class EvaluateRequest(BaseModel):
    seeds: int = Field(default=12, ge=2, le=24)
    seed_start: int = 100
    rounds: int = Field(default=24, ge=4, le=48)


class AppState:
    def __init__(self):
        self.policy: QPolicy = _load_or_train_policy()
        self.coordinator = PlatformCoordinatorAgent()
        self.catalog: Catalog = _init_catalog_with_personas()
        self.auth: AuthService = AuthService(
            self.catalog,
            store_path=RESULTS_DIR / "auth_users.json",
            secret_path=RESULTS_DIR / ".auth_secret",
        )
        self.platform: Platform = Platform(self.catalog, self.policy)
        self.interactive_round = 0
        self.arena_sim: Simulator = Simulator(seed=42, policy=self.policy)
        self.arena_logs: list[dict] = []
        self.evaluation_cache: dict | None = self._load_saved_eval()

    def _load_saved_eval(self) -> dict | None:
        if EVALUATION_PATH.exists():
            try:
                return json.loads(EVALUATION_PATH.read_text())
            except Exception:
                return None
        return None

    def reset_interactive(self) -> None:
        self.catalog = _init_catalog_with_personas()
        self.auth.sync_accounts_to_catalog(self.catalog)
        self.platform = Platform(self.catalog, self.policy)
        self.interactive_round = 0

    def reset_arena(
        self,
        seed: int = 42,
        approach: str = "learned",
        planning: bool = True,
        uncertainty: bool = True,
        dynamic: bool = True,
    ) -> None:
        self.arena_sim = Simulator(
            seed=seed,
            policy=self.policy,
            approach=approach,
            planning=planning,
            uncertainty=uncertainty,
            dynamic=dynamic,
        )
        self.arena_logs = []


state = AppState()
app = FastAPI(
    title="Dynamic Recommendation Platform (Modules 1-5)",
    description="Interactive 5-module AI recommendation platform with User, Merchant, Recommender, Fairness, and Coordinator agents.",
    version="2.0.0",
)

if FRONTEND_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")


@app.middleware("http")
async def _no_cache_frontend(request: Request, call_next):
    response = await call_next(request)
    if request.url.path == "/" or request.url.path.startswith("/static/"):
        response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
    return response


SESSION_COOKIE = "rec_session"


def _set_session_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        key=SESSION_COOKIE,
        value=token,
        httponly=True,
        samesite="lax",
        max_age=state.auth.ttl_seconds,
        path="/",
    )


def _clear_session_cookie(response: Response) -> None:
    response.delete_cookie(key=SESSION_COOKIE, path="/")


def _get_session_account(request: Request, strict: bool = False) -> Account | None:
    token = request.cookies.get(SESSION_COOKIE)
    if not token:
        return None
    account = state.auth.verify_token(token)
    if account is None and strict:
        raise HTTPException(status_code=401, detail="Invalid or expired session")
    if account is not None:
        state.auth.sync_accounts_to_catalog(state.catalog)
        state.platform.beliefs.ensure_user(account.user_id, account.declared_category)
    return account


def _resolve_target_user_id(request: Request, requested_uid: str | None) -> str:
    account = _get_session_account(request, strict=True)
    if account is not None:
        if requested_uid and requested_uid not in ("", "me") and requested_uid != account.user_id:
            raise HTTPException(status_code=403, detail="Cannot act on behalf of another shopper account")
        return account.user_id
    return requested_uid or "u0"


def _serialize_state(auth_account: Account | None = None) -> dict:
    fairness = state.coordinator.fairness.audit(state.catalog)
    users_payload = {}
    for uid, user in state.catalog.users.items():
        users_payload[uid] = {
            **asdict(user),
            "persona": state.coordinator.user_persona.describe(user),
            "beliefs": state.platform.beliefs.user_summary(uid, state.catalog.categories),
        }
    items_payload = []
    for item in state.catalog.items.values():
        rel = state.platform.beliefs.reliability[item.merchant].mean
        cred = state.platform.beliefs.claims[item.merchant].mean
        items_payload.append(
            {
                **asdict(item),
                "merchant_reliability": round(rel, 4),
                "claim_credibility": round(cred, 4),
            }
        )
    eval_summary = None
    if state.evaluation_cache:
        eval_summary = {
            "settings": state.evaluation_cache.get("settings"),
            "aggregate": state.evaluation_cache.get("aggregate"),
            "paired_differences": state.evaluation_cache.get("paired_differences"),
        }
    return {
        "states": list(INDIAN_STATES),
        "categories": state.catalog.categories,
        "related_categories": state.catalog.related_categories,
        "strategies": list(STRATEGIES),
        "users": users_payload,
        "merchants": {mid: asdict(m) for mid, m in state.catalog.merchants.items()},
        "items": items_payload,
        "interactions_count": len(state.catalog.interactions),
        "llm_status": state.coordinator.llm.status(),
        "fairness_audit": fairness,
        "policy_info": {
            "states_learned": len(state.policy.q),
            "metadata": {
                k: v for k, v in state.policy.metadata.items() if k != "training_rewards"
            },
        },
        "evaluation": eval_summary,
        "auth": {
            "authenticated": auth_account is not None,
            "user": auth_account.to_public_dict() if auth_account else None,
            "demo_accounts": state.auth.demo_directory(state.catalog),
        },
    }


@app.get("/")
def serve_index():
    index_path = FRONTEND_DIR / "index.html"
    if not index_path.exists():
        raise HTTPException(status_code=404, detail="Frontend assets missing")
    return FileResponse(str(index_path))


@app.get("/api/auth/me")
def auth_me(request: Request, response: Response):
    token = request.cookies.get(SESSION_COOKIE)
    if token:
        account = state.auth.verify_token(token)
        if account is None:
            res = JSONResponse(status_code=401, content={"detail": "Invalid or expired session"})
            _clear_session_cookie(res)
            return res
        state.auth.sync_accounts_to_catalog(state.catalog)
        state.platform.beliefs.ensure_user(account.user_id, account.declared_category)
        return {
            "authenticated": True,
            "user": account.to_public_dict(),
            "demo_accounts": state.auth.demo_directory(state.catalog),
        }
    return {
        "authenticated": False,
        "user": None,
        "demo_accounts": state.auth.demo_directory(state.catalog),
    }


@app.post("/api/auth/register")
def auth_register(payload: AuthRegisterRequest, response: Response):
    try:
        account = state.auth.register(
            state.catalog,
            username=payload.username,
            password=payload.password,
            name=payload.name,
            budget=payload.budget,
            region=payload.region,
            declared_category=payload.declared_category,
            allowed_categories=payload.allowed_categories,
        )
    except FileExistsError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    state.platform.beliefs.ensure_user(account.user_id, account.declared_category)
    state.platform.invalidate_graph()
    token = state.auth.issue_token(account)
    _set_session_cookie(response, token)
    return {
        "authenticated": True,
        "user": account.to_public_dict(),
        "state": _serialize_state(account),
    }


@app.post("/api/auth/login")
def auth_login(payload: AuthLoginRequest, response: Response):
    account = state.auth.authenticate(payload.username, payload.password)
    if account is None:
        raise HTTPException(status_code=401, detail="Invalid username or password")
    state.auth.sync_accounts_to_catalog(state.catalog)
    state.platform.beliefs.ensure_user(account.user_id, account.declared_category)
    token = state.auth.issue_token(account)
    _set_session_cookie(response, token)
    return {
        "authenticated": True,
        "user": account.to_public_dict(),
        "state": _serialize_state(account),
    }


@app.post("/api/auth/password")
def auth_change_password(payload: AuthPasswordRequest, request: Request):
    account = _get_session_account(request, strict=True)
    if account is None:
        raise HTTPException(status_code=401, detail="Sign in to change your password")
    try:
        state.auth.change_password(account, payload.current_password, payload.new_password)
    except PermissionError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"ok": True}


@app.post("/api/auth/logout")
def auth_logout(request: Request, response: Response):
    token = request.cookies.get(SESSION_COOKIE)
    if token:
        state.auth.revoke_token(token)
    _clear_session_cookie(response)
    return {
        "authenticated": False,
        "user": None,
        "state": _serialize_state(None),
    }


@app.get("/api/state")
def get_state(request: Request):
    account = _get_session_account(request, strict=False)
    return _serialize_state(account)


@app.get("/api/team")
def get_team():
    return {"group": "Group 13", "members": _load_team_members()}


@app.get("/api/recommendations/{user_id}")
def get_user_recommendations(user_id: str, request: Request, strategy_override: str | None = None):
    target_uid = _resolve_target_user_id(request, user_id)
    if target_uid not in state.catalog.users:
        raise HTTPException(status_code=404, detail=f"Unknown user '{target_uid}'")
    user = state.catalog.users[target_uid]
    decision = state.platform.recommend(
        user,
        strategy_override=strategy_override,
        allow_info_actions=False,
    )
    fairness = state.coordinator.fairness.audit(state.catalog)
    explanation = state.coordinator.recommender.explain_decision(
        user, decision, state.catalog, fairness_audit=fairness
    )
    return {
        "decision": decision,
        "explanation": explanation,
        "fairness_audit": fairness,
        "coordination_log": [
            f"Storefront recommendations for {user.name or user.id}: strategy={decision['strategy']}, status={decision['status']}.",
            f"FairnessAgent: status={fairness['status']} (Seller Fairness={fairness['merchant_jain']:.2f}).",
        ],
    }


@app.get("/api/item/{item_id}")
def get_item_details(item_id: str, request: Request, user_id: str | None = None):
    if item_id not in state.catalog.items:
        raise HTTPException(status_code=404, detail=f"Unknown item '{item_id}'")
    account = _get_session_account(request, strict=True)
    if account is not None:
        if user_id and user_id not in ("", "me") and user_id != account.user_id:
            raise HTTPException(status_code=403, detail="Cannot view shopper-specific eligibility for another user")
        resolved_uid = account.user_id
    else:
        resolved_uid = user_id

    if resolved_uid is not None and resolved_uid not in state.catalog.users:
        raise HTTPException(status_code=404, detail=f"Unknown user '{resolved_uid}'")

    item = state.catalog.items[item_id]
    user = state.catalog.users[resolved_uid] if resolved_uid is not None else None
    merchant = state.catalog.merchants[item.merchant]
    prediction = state.platform.beliefs.predict(user, item) if user is not None else None
    ineligible = hard_reasons(item, user, Constraints()) if user is not None else []
    paths = state.platform._get_graph().retrieve(user.id) if user is not None else {}

    related_cats = {item.category}
    for a, b in state.catalog.related_categories:
        if a == item.category:
            related_cats.add(b)
        elif b == item.category:
            related_cats.add(a)

    candidates = []
    for other in state.catalog.items.values():
        if other.id == item.id:
            continue
        if user is not None:
            if hard_reasons(other, user, Constraints()):
                continue
            p = state.platform.beliefs.predict(user, other)
            prob = p["purchase_probability"]
        else:
            if other.stock <= 0:
                continue
            prob = min(0.95, 0.2 + other.popularity / 500.0)
        cat_bonus = 0.25 if other.category == item.category else (0.12 if other.category in related_cats else 0.0)
        candidates.append((prob + cat_bonus, other, prob))
    candidates.sort(key=lambda row: (-row[0], row[1].id))

    reviews = []
    for ev in reversed(state.catalog.interactions):
        if ev.item == item_id and ev.kind == "review" and ev.rating is not None:
            reviewer = state.catalog.users.get(ev.user)
            reviews.append(
                {
                    "user_id": ev.user,
                    "user_name": reviewer.name if reviewer and reviewer.name else ev.user,
                    "rating": ev.rating,
                    "verified": ev.verified,
                    "gift": ev.gift,
                    "fulfilled": ev.fulfilled,
                    "round": ev.round,
                    "comment": ev.comment,
                }
            )

    return {
        "item": {
            **asdict(item),
            "merchant_name": merchant.name,
            "merchant_reliability": round(state.platform.beliefs.reliability[merchant.id].mean, 4),
            "claim_credibility": round(state.platform.beliefs.claims[merchant.id].mean, 4),
        },
        "merchant": asdict(merchant),
        "prediction": prediction,
        "ineligible_reasons": ineligible,
        "graph_path": paths.get(item_id, []),
        "reviews": reviews,
        "related_items": [
            {
                **asdict(other),
                "merchant_name": state.catalog.merchants[other.merchant].name,
                "match_probability": round(prob, 4),
            }
            for _, other, prob in candidates[:4]
        ],
    }


@app.post("/api/reset")
def reset_session(request: Request):
    account = _get_session_account(request, strict=False)
    state.reset_interactive()
    if account is not None:
        state.platform.beliefs.ensure_user(account.user_id, account.declared_category)
    return _serialize_state(account)


@app.patch("/api/user/{user_id}")
def update_user(user_id: str, payload: UserPatchRequest, request: Request):
    target_uid = _resolve_target_user_id(request, user_id)
    if target_uid not in state.catalog.users:
        raise HTTPException(status_code=404, detail=f"Unknown user '{target_uid}'")
    user = state.catalog.users[target_uid]
    if payload.budget is not None:
        user.budget = payload.budget
    if payload.region is not None:
        try:
            user.region = normalize_state(payload.region)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
    if payload.declared_category is not None:
        if payload.declared_category not in state.catalog.categories:
            raise HTTPException(status_code=400, detail="Unknown category")
        user.declared_category = payload.declared_category
        state.platform.invalidate_graph()
    if payload.allowed_categories is not None:
        invalid = [c for c in payload.allowed_categories if c not in state.catalog.categories]
        if invalid:
            raise HTTPException(status_code=400, detail=f"Unknown categories: {invalid}")
        user.allowed_categories = payload.allowed_categories
    state.auth.update_account_profile(user)
    account = _get_session_account(request, strict=False)
    return _serialize_state(account)


@app.post("/api/llm/config")
def configure_llm(payload: LLMConfigRequest):
    updates = payload.model_dump(exclude_none=True)
    # Do not wipe existing keys if empty string wasn't intended when switching modes.
    for key_field in ("gemini_api_key", "openai_api_key"):
        if key_field in updates and updates[key_field] == "":
            updates.pop(key_field)
    status = state.coordinator.llm.update_config(**updates)
    return {"llm_status": status}


@app.post("/api/llm/test")
def test_llm():
    return state.coordinator.llm.test_connection()


@app.post("/api/chat")
def chat_recommend(payload: ChatRequest, request: Request):
    target_uid = _resolve_target_user_id(request, payload.user_id)
    if target_uid not in state.catalog.users:
        raise HTTPException(status_code=404, detail=f"Unknown user '{target_uid}'")
    user = state.catalog.users[target_uid]
    result = state.coordinator.handle_chat_turn(
        state.platform,
        user,
        payload.message,
        total_budget=payload.total_budget,
        strategy_override=payload.strategy_override,
    )
    result["user"] = {
        **asdict(user),
        "beliefs": state.platform.beliefs.user_summary(user.id, state.catalog.categories),
    }
    return result


@app.post("/api/feedback")
def submit_feedback(payload: FeedbackRequest, request: Request):
    target_uid = _resolve_target_user_id(request, payload.user_id)
    if target_uid not in state.catalog.users:
        raise HTTPException(status_code=404, detail=f"Unknown user '{target_uid}'")
    if payload.item_id not in state.catalog.items:
        raise HTTPException(status_code=404, detail=f"Unknown item '{payload.item_id}'")
    user = state.catalog.users[target_uid]
    state.interactive_round += 1
    result = state.coordinator.handle_feedback_turn(
        state.platform,
        user,
        payload.item_id,
        payload.kind,
        rating=payload.rating,
        gift=payload.gift,
        review_text=payload.review_text,
        round_no=state.interactive_round,
    )
    account = _get_session_account(request, strict=False)
    result["state"] = _serialize_state(account)
    return result


@app.post("/api/arena/init")
def arena_init(payload: ArenaInitRequest):
    state.reset_arena(
        seed=payload.seed,
        approach=payload.approach,
        planning=payload.planning,
        uncertainty=payload.uncertainty,
        dynamic=payload.dynamic,
    )
    return {
        "round": state.arena_sim.current_round,
        "round_metrics": state.arena_sim.round_metrics,
        "logs": state.arena_logs,
        "metrics": state.arena_sim.metrics(),
    }


@app.post("/api/arena/step")
def arena_step():
    round_payload = state.arena_sim.step_round(keep_trace=True)
    agent_summary = state.coordinator.summarize_round(state.arena_sim, round_payload)
    state.arena_logs.append(agent_summary)
    return {
        "round": state.arena_sim.current_round,
        "step": round_payload,
        "agent_summary": agent_summary,
        "round_metrics": state.arena_sim.round_metrics,
        "events": state.arena_sim.events,
        "metrics": state.arena_sim.metrics(),
        "logs": state.arena_logs,
    }


@app.post("/api/arena/run")
def arena_run(payload: ArenaRunRequest):
    state.reset_arena(
        seed=payload.seed,
        approach=payload.approach,
        planning=payload.planning,
        uncertainty=payload.uncertainty,
        dynamic=payload.dynamic,
    )
    for _ in range(payload.rounds):
        round_payload = state.arena_sim.step_round(keep_trace=True)
        state.arena_logs.append(state.coordinator.summarize_round(state.arena_sim, round_payload))
    return {
        "round": state.arena_sim.current_round,
        "round_metrics": state.arena_sim.round_metrics,
        "events": state.arena_sim.events,
        "metrics": state.arena_sim.metrics(),
        "logs": state.arena_logs,
        "fairness_audit": state.coordinator.fairness.audit(state.arena_sim.catalog, state.arena_sim.records),
    }


@app.post("/api/train")
def retrain_policy(payload: TrainRequest):
    policy = train_policy(episodes=payload.episodes, rounds=payload.rounds, seed=payload.seed)
    policy.save(POLICY_PATH)
    state.policy = policy
    state.platform.policy = policy
    state.arena_sim.platform.policy = policy
    rewards = policy.metadata.get("training_rewards", [])
    return {
        "states_learned": len(policy.q),
        "training_decisions": policy.metadata.get("training_decisions", 0),
        "mean_last_20_reward": round(sum(rewards[-20:]) / max(1, len(rewards[-20:])), 4),
        "training_rewards": rewards,
    }


@app.post("/api/evaluate")
def run_evaluation(payload: EvaluateRequest):
    if not POLICY_PATH.exists():
        state.policy.save(POLICY_PATH)
    try:
        result = evaluate(
            POLICY_PATH,
            RESULTS_DIR,
            seeds=range(payload.seed_start, payload.seed_start + payload.seeds),
            rounds=payload.rounds,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    state.evaluation_cache = result
    return {
        "settings": result["settings"],
        "aggregate": result["aggregate"],
        "paired_differences": result["paired_differences"],
    }
