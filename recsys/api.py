"""FastAPI backend serving the 5-module Recommendation Platform and web frontend."""
from __future__ import annotations

from dataclasses import asdict
import json
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .evaluation import evaluate
from .genai import PlatformCoordinatorAgent
from .models import Catalog, load_catalog
from .platform import Platform
from .rl import QPolicy, STRATEGIES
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
    user_id: str = "u0"
    message: str = Field(..., min_length=1, max_length=1000)
    total_budget: float | None = Field(default=None, ge=0)
    strategy_override: Literal["popular", "personalized", "diverse", "fair", "explore"] | None = None


class FeedbackRequest(BaseModel):
    user_id: str = "u0"
    item_id: str
    kind: Literal["click", "like", "purchase", "reject", "ignore", "review"]
    rating: float | None = Field(default=None, ge=0.0, le=1.0)
    gift: bool = False
    review_text: str = ""


class UserPatchRequest(BaseModel):
    budget: float | None = Field(default=None, ge=0)
    region: Literal["north", "south"] | None = None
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


def _serialize_state() -> dict:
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
    }


@app.get("/")
def serve_index():
    index_path = FRONTEND_DIR / "index.html"
    if not index_path.exists():
        raise HTTPException(status_code=404, detail="Frontend assets missing")
    return FileResponse(str(index_path))


@app.get("/api/state")
def get_state():
    return _serialize_state()


@app.get("/api/team")
def get_team():
    return {"group": "Group 13", "members": _load_team_members()}


@app.post("/api/reset")
def reset_session():
    state.reset_interactive()
    return _serialize_state()


@app.patch("/api/user/{user_id}")
def update_user(user_id: str, payload: UserPatchRequest):
    if user_id not in state.catalog.users:
        raise HTTPException(status_code=404, detail=f"Unknown user '{user_id}'")
    user = state.catalog.users[user_id]
    if payload.budget is not None:
        user.budget = payload.budget
    if payload.region is not None:
        user.region = payload.region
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
    return _serialize_state()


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
def chat_recommend(payload: ChatRequest):
    if payload.user_id not in state.catalog.users:
        raise HTTPException(status_code=404, detail=f"Unknown user '{payload.user_id}'")
    user = state.catalog.users[payload.user_id]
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
def submit_feedback(payload: FeedbackRequest):
    if payload.user_id not in state.catalog.users:
        raise HTTPException(status_code=404, detail=f"Unknown user '{payload.user_id}'")
    if payload.item_id not in state.catalog.items:
        raise HTTPException(status_code=404, detail=f"Unknown item '{payload.item_id}'")
    user = state.catalog.users[payload.user_id]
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
    result["state"] = _serialize_state()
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
