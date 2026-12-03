"""Module 5: Multi-Agent Generative AI layer grounded in Modules 1-4 outputs.

Provides a hybrid LLM adapter (Gemini, OpenAI-compatible, local Ollama, and a
zero-credential structured-agent fallback) plus five coordinating agents:
RecommenderAgent, UserAgentPersona, MerchantAgent, FairnessAgent, and
PlatformCoordinatorAgent. The LLM never selects products independently; it
interprets natural language, asks clarifications, monitors fairness/merchants,
and explains strictly the outputs produced by Modules 1-4.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
import json
import math
import os
import re
import time
import urllib.error
import urllib.request

from .models import Catalog, Interaction, User
from .search import Constraints, hard_reasons


def _strip_json_fences(text: str) -> str:
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    return cleaned.strip()


@dataclass
class LLMConfig:
    mode: str = "auto"  # auto | gemini | openai | ollama | offline
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"
    openai_api_key: str = ""
    openai_base_url: str = "https://api.openai.com/v1"
    openai_model: str = "gpt-4o-mini"
    ollama_host: str = "http://localhost:11434"
    ollama_model: str = "llama3.2"
    timeout_sec: float = 12.0


class LLMClient:
    """Zero-dependency HTTP client supporting Gemini, OpenAI-compatible APIs, Ollama, and offline fallback."""

    def __init__(self, config: LLMConfig | None = None):
        self.config = config or LLMConfig(
            mode=os.getenv("AGY_LLM_MODE", os.getenv("RECSYS_LLM_MODE", "auto")).lower(),
            gemini_api_key=os.getenv("GEMINI_API_KEY", ""),
            gemini_model=os.getenv("GEMINI_MODEL", "gemini-2.5-flash"),
            openai_api_key=os.getenv("OPENAI_API_KEY", ""),
            openai_base_url=os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1"),
            openai_model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
            ollama_host=os.getenv("OLLAMA_HOST", "http://localhost:11434"),
            ollama_model=os.getenv("OLLAMA_MODEL", ""),
        )
        self.last_error: str | None = None
        self.last_provider_used: str = "structured_fallback"

    def update_config(self, **kwargs) -> dict:
        for key, value in kwargs.items():
            if hasattr(self.config, key) and value is not None:
                setattr(self.config, key, value)
        self.last_error = None
        return self.status()

    def _resolve_provider(self) -> tuple[str, str]:
        mode = self.config.mode.lower()
        if mode == "offline":
            return "structured_fallback", "deterministic-agent"
        if mode == "gemini" or (mode == "auto" and self.config.gemini_api_key):
            if self.config.gemini_api_key:
                return "gemini", self.config.gemini_model
        if mode == "openai" or (mode == "auto" and self.config.openai_api_key):
            if self.config.openai_api_key:
                return "openai", self.config.openai_model
        if mode == "ollama" or (mode == "auto" and self.config.ollama_model):
            model = self.config.ollama_model or "llama3.2"
            return "ollama", model
        return "structured_fallback", "deterministic-agent"

    def status(self) -> dict:
        provider, model = self._resolve_provider()
        return {
            "mode": self.config.mode,
            "active_provider": provider,
            "model": model,
            "live_llm_enabled": provider != "structured_fallback",
            "last_provider_used": self.last_provider_used,
            "last_error": self.last_error,
            "configured": {
                "gemini": bool(self.config.gemini_api_key),
                "openai": bool(self.config.openai_api_key),
                "ollama": bool(self.config.ollama_model),
            },
        }

    def _post_json(self, url: str, payload: dict, headers: dict[str, str] | None = None) -> dict:
        body = json.dumps(payload).encode("utf-8")
        req_headers = {"Content-Type": "application/json", **(headers or {})}
        request = urllib.request.Request(url, data=body, headers=req_headers, method="POST")
        with urllib.request.urlopen(request, timeout=self.config.timeout_sec) as response:
            return json.loads(response.read().decode("utf-8"))

    def complete_text(self, system_prompt: str, user_prompt: str, expect_json: bool = False) -> tuple[str | None, str, str | None]:
        provider, model = self._resolve_provider()
        if provider == "structured_fallback":
            self.last_provider_used = "structured_fallback"
            return None, "structured_fallback", None

        try:
            if provider == "gemini":
                url = (
                    f"https://generativelanguage.googleapis.com/v1beta/models/"
                    f"{model}:generateContent?key={self.config.gemini_api_key}"
                )
                gen_cfg: dict = {"temperature": 0.2 if expect_json else 0.4}
                if expect_json:
                    gen_cfg["responseMimeType"] = "application/json"
                data = self._post_json(
                    url,
                    {
                        "systemInstruction": {"parts": [{"text": system_prompt}]},
                        "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
                        "generationConfig": gen_cfg,
                    },
                )
                text = data["candidates"][0]["content"]["parts"][0]["text"]
            elif provider == "openai":
                base = self.config.openai_base_url.rstrip("/")
                payload: dict = {
                    "model": model,
                    "temperature": 0.2 if expect_json else 0.4,
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                }
                if expect_json:
                    payload["response_format"] = {"type": "json_object"}
                data = self._post_json(
                    f"{base}/chat/completions",
                    payload,
                    headers={"Authorization": f"Bearer {self.config.openai_api_key}"},
                )
                text = data["choices"][0]["message"]["content"]
            elif provider == "ollama":
                host = self.config.ollama_host.rstrip("/")
                payload = {
                    "model": model,
                    "stream": False,
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                }
                if expect_json:
                    payload["format"] = "json"
                data = self._post_json(f"{host}/api/chat", payload)
                text = data["message"]["content"]
            else:
                return None, "structured_fallback", None

            self.last_error = None
            self.last_provider_used = provider
            return text.strip(), provider, None
        except (urllib.error.URLError, urllib.error.HTTPError, KeyError, IndexError, TimeoutError, ValueError) as exc:
            self.last_error = str(exc)
            self.last_provider_used = "structured_fallback"
            return None, "structured_fallback", str(exc)

    def complete_json(self, system_prompt: str, user_prompt: str) -> tuple[dict | None, str, str | None]:
        raw, provider, err = self.complete_text(system_prompt, user_prompt, expect_json=True)
        if not raw:
            return None, provider, err
        try:
            parsed = json.loads(_strip_json_fences(raw))
            if isinstance(parsed, dict):
                return parsed, provider, None
        except json.JSONDecodeError as exc:
            self.last_error = f"Invalid JSON from {provider}: {exc}"
        return None, "structured_fallback", self.last_error

    def test_connection(self) -> dict:
        started = time.perf_counter()
        provider, model = self._resolve_provider()
        if provider == "structured_fallback":
            return {
                "ok": True,
                "provider": "structured_fallback",
                "model": model,
                "latency_ms": 0.0,
                "message": "Running in zero-credential structured fallback mode. Add a Gemini, OpenAI, or Ollama configuration to test a live LLM.",
            }
        text, used, err = self.complete_text(
            "Reply concisely in one short sentence confirming you are online.",
            "Confirm connection for the Dynamic Recommendation Platform.",
        )
        elapsed_ms = round((time.perf_counter() - started) * 1000, 1)
        return {
            "ok": text is not None,
            "provider": used,
            "model": model,
            "latency_ms": elapsed_ms,
            "message": text or f"Connection failed ({err}); fell back to structured mode.",
            "error": err,
        }


class RecommenderAgent:
    """Parses NL preferences/constraints, asks clarifications, and explains Modules 1-4 outputs."""

    _STRATEGY_HINTS = {
        "popular": ("popular", "trending", "best seller", "bestseller", "most bought"),
        "diverse": ("diverse", "variety", "mix", "different categories"),
        "fair": ("fair", "small merchant", "new merchant", "independent", "less exposed"),
        "explore": ("explore", "surprise", "new category", "discover", "unfamiliar"),
        "personalized": ("best for me", "personalized", "usual", "favorite", "top pick"),
    }

    def __init__(self, llm: LLMClient):
        self.llm = llm

    def parse_user_message(self, message: str, user: User, catalog: Catalog) -> dict:
        """Extract structured constraints, category intents, and strategy hints from natural language."""
        text = (message or "").strip()
        lower = text.lower()
        categories = catalog.categories

        # Deterministic baseline parser (always available and used to validate/fallback LLM output).
        parsed = {
            "budget": None,
            "total_budget": None,
            "allowed_categories": None,
            "preferred_category": None,
            "region": None,
            "strategy_hint": None,
            "feedback_signal": None,
            "needs_clarification": False,
            "raw_message": text,
            "parser_mode": "structured_fallback",
        }

        total_match = re.search(r"(?:total|cart|overall)\s*(?:budget|limit|under|max)?\s*(?:of|is|=|:)?\s*\$?(\d+(?:\.\d+)?)", lower)
        if total_match:
            parsed["total_budget"] = float(total_match.group(1))

        cleaned_for_item_budget = re.sub(
            r"(?:total|cart|overall)\s*(?:budget|limit|under|max)?\s*(?:of|is|=|:)?\s*\$?\d+(?:\.\d+)?",
            "",
            lower,
        )
        budget_match = re.search(
            r"(?:under|below|max|budget|less than|up to|within)\s*(?:of|is|=|:)?\s*\$?(\d+(?:\.\d+)?)",
            cleaned_for_item_budget,
        )
        if budget_match:
            parsed["budget"] = float(budget_match.group(1))

        if any(r in lower for r in ("north", "northern")):
            parsed["region"] = "north"
        elif any(r in lower for r in ("south", "southern")):
            parsed["region"] = "south"

        mentioned_cats = [c for c in categories if re.search(rf"\b{re.escape(c)}\b", lower)]
        if mentioned_cats:
            if any(phrase in lower for phrase in ("only ", "just ", "strictly ", "restrict to", "allow ")):
                parsed["allowed_categories"] = mentioned_cats
            elif any(phrase in lower for phrase in ("no ", "avoid ", "exclude ", "not ")):
                excluded = {c for c in categories if re.search(rf"(?:no|avoid|exclude|not)\s+{re.escape(c)}\b", lower)}
                remaining = [c for c in categories if c not in excluded]
                if remaining:
                    parsed["allowed_categories"] = remaining
            else:
                parsed["preferred_category"] = mentioned_cats[0]

        for strat, keywords in self._STRATEGY_HINTS.items():
            if any(k in lower for k in keywords):
                parsed["strategy_hint"] = strat
                break

        if any(w in lower for w in ("too expensive", "cheaper", "lower cost", "less pricey", "afford")):
            parsed["feedback_signal"] = "too_expensive"
            if parsed["budget"] is None:
                parsed["budget"] = round(max(8.0, user.budget * 0.75), 2)
        elif any(w in lower for w in ("don't like", "dislike", "reject", "bad", "not interested", "hate")):
            parsed["feedback_signal"] = "reject"
        elif any(w in lower for w in ("more variety", "something else", "different", "bored")):
            parsed["feedback_signal"] = "more_variety"
            parsed["strategy_hint"] = parsed["strategy_hint"] or "diverse"

        vague_phrases = ("help", "anything", "not sure", "recommend something", "what should i buy", "surprise")
        if (
            not mentioned_cats
            and parsed["budget"] is None
            and parsed["total_budget"] is None
            and parsed["strategy_hint"] is None
            and (len(lower.split()) <= 5 or any(p in lower for p in vague_phrases))
        ):
            parsed["needs_clarification"] = True

        # Optionally refine with live LLM while strictly sanitizing fields against the catalog.
        if self.llm.status()["live_llm_enabled"] and text:
            sys_prompt = (
                "Extract recommendation constraints from the user message as JSON with keys: "
                "budget (number|null), total_budget (number|null), allowed_categories (array of strings|null), "
                "preferred_category (string|null), region ('north'|'south'|null), "
                "strategy_hint ('popular'|'personalized'|'diverse'|'fair'|'explore'|null), "
                "feedback_signal ('too_expensive'|'reject'|'more_variety'|null), "
                "needs_clarification (boolean). "
                f"Valid categories: {categories}."
            )
            llm_data, provider, _ = self.llm.complete_json(sys_prompt, f"User ({user.id}, current budget={user.budget}, region={user.region}): {text}")
            if llm_data:
                parsed["parser_mode"] = provider
                if isinstance(llm_data.get("budget"), (int, float)) and llm_data["budget"] >= 0:
                    parsed["budget"] = float(llm_data["budget"])
                if isinstance(llm_data.get("total_budget"), (int, float)) and llm_data["total_budget"] >= 0:
                    parsed["total_budget"] = float(llm_data["total_budget"])
                if isinstance(llm_data.get("allowed_categories"), list):
                    valid_cats = [c for c in llm_data["allowed_categories"] if c in categories]
                    if valid_cats:
                        parsed["allowed_categories"] = valid_cats
                if llm_data.get("preferred_category") in categories:
                    parsed["preferred_category"] = llm_data["preferred_category"]
                if llm_data.get("region") in {"north", "south"}:
                    parsed["region"] = llm_data["region"]
                if llm_data.get("strategy_hint") in {"popular", "personalized", "diverse", "fair", "explore"}:
                    parsed["strategy_hint"] = llm_data["strategy_hint"]
                if llm_data.get("feedback_signal") in {"too_expensive", "reject", "more_variety"}:
                    parsed["feedback_signal"] = llm_data["feedback_signal"]
                if isinstance(llm_data.get("needs_clarification"), bool):
                    parsed["needs_clarification"] = llm_data["needs_clarification"]
        return parsed

    def generate_clarification(self, user: User, target_category: str, beliefs, plan_trace: dict | None) -> tuple[str, str]:
        belief = beliefs.preferences[user.id, target_category]
        fallback = (
            f"Before locking in your next slate, would you like to explore {target_category} options "
            f"(current confidence: {belief.mean:.2f} +/- {belief.std:.2f}) within your {user.budget:.0f}-unit "
            f"per-item budget for delivery to {user.region}?"
        )
        if not self.llm.status()["live_llm_enabled"]:
            return fallback, "structured_fallback"
        prompt = (
            f"User {user.id} (budget={user.budget}, region={user.region}, declared_category={user.declared_category}, "
            f"allowed_categories={user.allowed_categories or 'all'}). "
            f"Most uncertain category={target_category} (mean={belief.mean:.2f}, std={belief.std:.2f}). "
            f"Planner trace={json.dumps(plan_trace or {})}. "
            "Ask one concise, friendly clarification question to resolve their preference and budget intent."
        )
        text, provider, _ = self.llm.complete_text(
            "You are the Recommender Agent in a multi-agent shopping platform. Ask one clear clarification question.",
            prompt,
        )
        return (text or fallback), provider

    def explain_decision(
        self,
        user: User,
        decision: dict,
        catalog: Catalog,
        parsed_intent: dict | None = None,
        fairness_audit: dict | None = None,
    ) -> dict:
        """Produce a grounded natural-language explanation strictly over Modules 1-4 outputs."""
        items_ids: list[str] = decision.get("items", [])
        intent = decision.get("intent", "familiar")
        strategy = decision.get("strategy", "personalized")
        status = decision.get("status", "satisfied")
        slate = decision.get("slate", {})
        rejected = slate.get("rejected", {})
        shortfalls = slate.get("explanations", [])
        paths = decision.get("paths", {})
        predictions = decision.get("predictions", {})
        plan = decision.get("plan", {})

        # Build deterministic grounded baseline first (also guarantees zero hallucinated items).
        item_explanations: dict[str, str] = {}
        favorite = decision.get("favorite_category", user.declared_category)
        for item_id in items_ids:
            item = catalog.items[item_id]
            pred = predictions.get(item_id, {})
            path_str = " -> ".join(paths.get(item_id, []))
            role_note = (
                f"matches your primary interest in {item.category}"
                if item.category == favorite
                else f"introduces {item.category} for cross-category {strategy} coverage"
            )
            if item.promo_label:
                role_note += f" (includes merchant offer: {item.promo_label})"
            item_explanations[item_id] = (
                f"{item.name} ({item.price:.2f}, {item.category}, {item.merchant}) {role_note}. "
                f"Graph path: [{path_str}]. "
                f"Estimated purchase prob: {pred.get('purchase_probability', 0.0):.2f}, "
                f"preference belief: {pred.get('preference', 0.0):.2f} (+/-{pred.get('uncertainty', 0.0):.2f}), "
                f"merchant reliability: {pred.get('reliability', 0.0):.2f}."
            )

        if status == "information_action":
            headline = (
                "Clarifying preferences before recommending"
                if intent == "ask_preference"
                else "Taking a brief rest turn to relieve category fatigue"
            )
            overall = (
                f"A* planner selected `{intent}` (reasons: {', '.join(plan.get('reasons', ['policy']))}). "
                f"Current satisfaction is {user.satisfaction:.2f}; no products were pushed this turn."
            )
        elif not items_ids:
            headline = "No items satisfied all mandatory user constraints"
            top_reasons = ", ".join(f"{k}: {v}" for k, v in sorted(rejected.items(), key=lambda x: -x[1])[:4])
            overall = (
                f"Hard constraints (budget <= {user.budget:.2f}, region={user.region}, stock > 0"
                f"{', allowed=' + ','.join(user.allowed_categories) if user.allowed_categories else ''}) "
                f"filtered out all candidates ({top_reasons}). Hard constraints are never relaxed."
            )
        else:
            tradeoff_note = "; ".join(shortfalls) if shortfalls else "All soft category and merchant targets satisfied."
            fairness_note = ""
            if fairness_audit and fairness_audit.get("status") != "balanced":
                fairness_note = f" Fairness watch: {', '.join(fairness_audit.get('findings', [])[:1])}."
            headline = f"Recommended {len(items_ids)} items via {strategy} strategy ({intent})"
            overall = (
                f"Selected by Q-learning ({strategy}) under A* campaign intent {intent} "
                f"(plan actions: {' -> '.join(plan.get('actions', [intent]))}). "
                f"CSP explored {slate.get('explored', 0)} combinations from a {slate.get('pool_size', len(items_ids))}-item pool; "
                f"filtered counts: {rejected or 'none'}. Trade-offs: {tradeoff_note}{fairness_note}"
            )

        provider_used = "structured_fallback"
        if self.llm.status()["live_llm_enabled"] and items_ids:
            grounded_context = {
                "user": {
                    "id": user.id,
                    "budget": user.budget,
                    "region": user.region,
                    "declared_category": user.declared_category,
                    "allowed_categories": user.allowed_categories,
                },
                "parsed_request": (parsed_intent or {}).get("raw_message"),
                "strategy": strategy,
                "campaign_intent": intent,
                "plan_actions": plan.get("actions", []),
                "status": status,
                "rejected_counts": rejected,
                "soft_tradeoffs": shortfalls,
                "items": [
                    {
                        "id": iid,
                        "name": catalog.items[iid].name,
                        "category": catalog.items[iid].category,
                        "merchant": catalog.items[iid].merchant,
                        "price": catalog.items[iid].price,
                        "promo": catalog.items[iid].promo_label,
                        "graph_path": paths.get(iid, []),
                        "predictions": predictions.get(iid, {}),
                    }
                    for iid in items_ids
                ],
                "fairness_status": (fairness_audit or {}).get("status"),
            }
            llm_json, provider_used, _ = self.llm.complete_json(
                "You are the Recommender Agent. Explain ONLY the exact provided items (never invent new item IDs). "
                "Return JSON with keys: headline (string), overall_reasoning (string), "
                "item_explanations (object mapping each exact item id to a 1-2 sentence explanation covering preference match, "
                "diversity/exploration role, and constraint trade-offs).",
                json.dumps(grounded_context),
            )
            if llm_json:
                if isinstance(llm_json.get("headline"), str) and llm_json["headline"].strip():
                    headline = llm_json["headline"].strip()
                if isinstance(llm_json.get("overall_reasoning"), str) and llm_json["overall_reasoning"].strip():
                    overall = llm_json["overall_reasoning"].strip()
                raw_item_map = llm_json.get("item_explanations", {})
                if isinstance(raw_item_map, dict):
                    for iid in items_ids:
                        val = raw_item_map.get(iid)
                        if isinstance(val, str) and val.strip():
                            item_explanations[iid] = val.strip()

        return {
            "headline": headline,
            "overall_reasoning": overall,
            "item_explanations": item_explanations,
            "generation_mode": provider_used,
        }


class UserAgentPersona:
    """Models heterogeneous user decision styles and produces persona-grounded reactions."""

    _PROFILES = {
        "budget_conscious": "Price-sensitive shopper; prioritizes value within tight budgets and rejects overpriced items.",
        "curious_explorer": "Open to unfamiliar categories when confidence and novelty balance well.",
        "quality_focused": "Prioritizes merchant reliability, verified reviews, and fulfillment track record.",
        "variety_seeker": "Dislikes repetitive categories; rewards diverse multi-merchant slates.",
        "loyal_pragmatist": "Sticks to allowed/declared categories and prefers familiar dependable products.",
        "deal_hunter": "Responds strongly to merchant promotions, price drops, and comparative alternatives.",
    }

    def describe(self, user: User) -> dict:
        return {
            "user_id": user.id,
            "decision_style": user.decision_style,
            "exploration_willingness": user.exploration_willingness,
            "profile": self._PROFILES.get(user.decision_style, "Balanced dynamic shopper."),
        }

    def react_to_turn(self, user: User, record: dict, catalog: Catalog) -> str:
        feedback = record.get("feedback", [])
        items = [catalog.items[i].name for i in record.get("items", []) if i in catalog.items]
        if not items:
            if record.get("intent") == "ask_preference":
                return f"[{user.id} / {user.decision_style}] Answered preference clarification."
            if record.get("intent") == "wait":
                return f"[{user.id} / {user.decision_style}] Took a rest turn; satisfaction recovered to {user.satisfaction:.2f}."
            return f"[{user.id} / {user.decision_style}] Received empty slate under budget={user.budget:.1f}."
        pairs = ", ".join(f"{name} -> {fb}" for name, fb in zip(items, feedback))
        return f"[{user.id} / {user.decision_style}] Reacted to slate: {pairs}."


class MerchantAgent:
    """Monitors merchant visibility/reviews/stock and coordinates proactive merchant offers."""

    def __init__(self, llm: LLMClient):
        self.llm = llm

    def review_and_act(
        self,
        catalog: Catalog,
        beliefs,
        recent_events: list[dict],
        allow_autonomous_action: bool = False,
    ) -> dict:
        actions: list[dict] = []
        messages: list[str] = []

        for evt in recent_events:
            kind = evt.get("kind")
            if kind == "merchant_response":
                messages.append(
                    f"Merchant {evt['merchant']} replied to negative review on {evt['item']}: "
                    f"updated description v{evt['description_version']} and discounted price to {evt['new_price']:.2f}."
                )
            elif kind == "merchant_promotion":
                messages.append(
                    f"Merchant {evt['merchant']} launched visibility promo on {evt['item']} at {evt['new_price']:.2f}."
                )
            elif kind == "merchant_restock":
                messages.append(
                    f"Merchant {evt['merchant']} restocked {evt['items']} items to {evt['stock']} units."
                )

        if allow_autonomous_action:
            # In interactive sessions, respond directly if a merchant has a recent unaddressed low review.
            exposures = [m.exposure for m in catalog.merchants.values()]
            mean_exp = sum(exposures) / max(1, len(exposures))
            for merchant in sorted(catalog.merchants.values(), key=lambda m: (m.exposure, m.id)):
                if mean_exp > 2 and merchant.exposure < 0.45 * mean_exp:
                    promo_item = max(
                        (i for i in catalog.items.values() if i.merchant == merchant.id and i.stock > 0),
                        key=lambda i: i.stock,
                        default=None,
                    )
                    if promo_item and not promo_item.promo_label:
                        promo_item.price = round(max(1.0, promo_item.price * 0.92), 2)
                        promo_item.promo_label = "8% visibility promo"
                        merchant.responses += 1
                        actions.append(
                            {
                                "merchant": merchant.id,
                                "action": "visibility_promo",
                                "item": promo_item.id,
                                "new_price": promo_item.price,
                            }
                        )
                        messages.append(
                            f"MerchantAgent ({merchant.id}): exposure ({merchant.exposure}) trailed mean ({mean_exp:.1f}); "
                            f"applied 8% promo on {promo_item.id} (now {promo_item.price:.2f})."
                        )
                        break

        summary = " | ".join(messages) if messages else "All merchants operating within normal stock and review thresholds."
        return {
            "actions": actions,
            "messages": messages,
            "summary": summary,
        }


class FairnessAgent:
    """Monitors merchant exposure, category entropy, and user-group treatment equity."""

    def __init__(self, llm: LLMClient):
        self.llm = llm

    def audit(self, catalog: Catalog, records: list[dict] | None = None) -> dict:
        exposures = {m.id: m.exposure for m in catalog.merchants.values()}
        vals = list(exposures.values())
        total_exp = sum(vals)
        merchant_jain = (sum(vals) ** 2 / (len(vals) * sum(v * v for v in vals))) if any(vals) else 1.0
        mean_exp = total_exp / max(1, len(vals))
        underexposed = [mid for mid, exp in exposures.items() if total_exp >= 6 and exp < 0.5 * mean_exp]

        # Category exposure distribution across catalog interactions.
        cat_counts = {c: 0 for c in catalog.categories}
        for event in catalog.interactions:
            item = catalog.items.get(event.item)
            if item and event.kind in {"click", "like", "purchase", "ignore", "reject"}:
                cat_counts[item.category] = cat_counts.get(item.category, 0) + 1
        cat_total = sum(cat_counts.values())
        if cat_total > 0:
            category_entropy = (
                -sum((n / cat_total) * math.log(n / cat_total) for n in cat_counts.values() if n > 0)
                / math.log(max(2, len(catalog.categories)))
            )
        else:
            category_entropy = 1.0

        # User-group feasibility & satisfaction check (region, tight budget, allow-list).
        constraints = Constraints()
        user_coverage = {}
        disadvantaged_users = []
        for user in catalog.users.values():
            feasible_count = sum(1 for item in catalog.items.values() if not hard_reasons(item, user, constraints))
            user_coverage[user.id] = {
                "feasible_items": feasible_count,
                "satisfaction": round(user.satisfaction, 3),
                "budget": user.budget,
                "region": user.region,
                "restricted_categories": bool(user.allowed_categories),
            }
            if feasible_count < 3 or user.satisfaction < 0.45:
                disadvantaged_users.append(user.id)

        findings = []
        recommendations = []
        if total_exp >= 6 and merchant_jain < 0.60:
            findings.append(f"Low merchant exposure equality (Jain={merchant_jain:.2f}; underexposed: {underexposed}).")
            recommendations.append("Favor `fair` strategy or `merchant_promotion` to lift underexposed merchants.")
        elif underexposed:
            findings.append(f"Merchants trailing average exposure: {', '.join(underexposed)}.")
            recommendations.append("Include low-exposure merchant representatives in candidate pools.")

        if cat_total >= 6 and category_entropy < 0.70:
            findings.append(f"Category exposure concentrated (entropy={category_entropy:.2f}).")
            recommendations.append("Increase `diverse` or `explore` weight to avoid category echo chambers.")

        if disadvantaged_users:
            findings.append(f"Constrained or low-satisfaction users detected: {', '.join(disadvantaged_users)}.")
            recommendations.append("Use `lower_cost_alternative` or check regional/allow-list stock coverage.")

        status = "balanced"
        if (total_exp >= 6 and merchant_jain < 0.50) or (cat_total >= 6 and category_entropy < 0.60) or len(disadvantaged_users) >= 2:
            status = "imbalanced"
        elif findings:
            status = "watch"

        return {
            "status": status,
            "merchant_jain": round(merchant_jain, 4),
            "category_entropy": round(category_entropy, 4),
            "merchant_exposures": exposures,
            "underexposed_merchants": underexposed,
            "category_counts": cat_counts,
            "user_coverage": user_coverage,
            "disadvantaged_users": disadvantaged_users,
            "findings": findings or ["Merchant exposure, category diversity, and user feasibility are within balanced bounds."],
            "recommendations": recommendations or ["Maintain current adaptive strategy balance."],
        }


class PlatformCoordinatorAgent:
    """Orchestrates Modules 1-4 outputs with the four specialist Module 5 agents."""

    def __init__(self, llm: LLMClient | None = None):
        self.llm = llm or LLMClient()
        self.recommender = RecommenderAgent(self.llm)
        self.user_persona = UserAgentPersona()
        self.merchant = MerchantAgent(self.llm)
        self.fairness = FairnessAgent(self.llm)

    def handle_chat_turn(
        self,
        platform,
        user: User,
        message: str,
        total_budget: float | None = None,
        strategy_override: str | None = None,
    ) -> dict:
        """Process a natural-language user prompt through Modules 1-5 and return grounded output."""
        parsed = self.recommender.parse_user_message(message, user, platform.catalog)

        if parsed["budget"] is not None:
            user.budget = parsed["budget"]
        if parsed["region"] is not None:
            user.region = parsed["region"]
        if parsed["allowed_categories"] is not None:
            user.allowed_categories = parsed["allowed_categories"]
        if parsed["preferred_category"] is not None and parsed["preferred_category"] != user.declared_category:
            user.declared_category = parsed["preferred_category"]
            platform.invalidate_graph()
        if parsed["feedback_signal"] == "reject":
            user.last_feedback = "reject"

        effective_strategy = strategy_override or parsed["strategy_hint"]
        effective_total_budget = total_budget if total_budget is not None else parsed["total_budget"]
        constraints = None
        if effective_total_budget is not None:
            constraints = Constraints(
                total_budget=effective_total_budget,
                diversity_weight=0.55 if effective_strategy == "diverse" else 0.20,
                fairness_weight=0.55 if effective_strategy == "fair" else 0.15,
            )

        # If the user asked an underspecified question and needs clarification, run planner/clarification.
        decision = platform.recommend(
            user,
            constraints_override=constraints,
            strategy_override=effective_strategy,
            allow_info_actions=not (effective_strategy or parsed["preferred_category"] or parsed["budget"] is not None),
        )

        # When the planner emits an information action (ask_preference/wait), generate natural-language prompt.
        clarification_text = None
        clarification_mode = None
        if decision["status"] == "information_action" and decision["intent"] == "ask_preference":
            target_cat = decision.get("target_category", user.declared_category)
            clarification_text, clarification_mode = self.recommender.generate_clarification(
                user, target_cat, platform.beliefs, decision.get("plan")
            )
            # Also provide a concrete preview slate if user explicitly gave constraints or wants items now.
            if parsed["needs_clarification"] is False:
                decision = platform.recommend(
                    user,
                    constraints_override=constraints,
                    strategy_override=effective_strategy,
                    allow_info_actions=False,
                )

        fairness_audit = self.fairness.audit(platform.catalog)
        explanation = self.recommender.explain_decision(
            user, decision, platform.catalog, parsed_intent=parsed, fairness_audit=fairness_audit
        )
        if clarification_text and decision["status"] == "information_action":
            explanation["clarification_question"] = clarification_text
            explanation["generation_mode"] = clarification_mode

        merchant_report = self.merchant.review_and_act(
            platform.catalog, platform.beliefs, recent_events=[], allow_autonomous_action=True
        )
        coordination_log = [
            f"Coordinator -> RecommenderAgent: parsed NL intent ({parsed['parser_mode']}).",
            f"Modules 1-4 pipeline: intent={decision['intent']}, strategy={decision['strategy']}, status={decision['status']}.",
            f"FairnessAgent: status={fairness_audit['status']} (Jain={fairness_audit['merchant_jain']:.2f}, Entropy={fairness_audit['category_entropy']:.2f}).",
            f"MerchantAgent: {merchant_report['summary']}",
        ]

        return {
            "parsed_request": parsed,
            "decision": decision,
            "explanation": explanation,
            "clarification": clarification_text,
            "fairness_audit": fairness_audit,
            "merchant_report": merchant_report,
            "user_persona": self.user_persona.describe(user),
            "coordination_log": coordination_log,
            "llm_status": self.llm.status(),
        }

    def handle_feedback_turn(
        self,
        platform,
        user: User,
        item_id: str,
        kind: str,
        rating: float | None = None,
        gift: bool = False,
        review_text: str = "",
        round_no: int = 0,
    ) -> dict:
        """Apply interactive user feedback to Modules 1-4 and trigger Merchant/Fairness agent checks."""
        if item_id not in platform.catalog.items:
            raise KeyError(f"Unknown item {item_id}")
        item = platform.catalog.items[item_id]
        fulfilled = True if kind == "purchase" else (False if (kind == "review" and (rating or 0.5) < 0.35) else None)
        if kind == "review" and rating is None:
            rating = 0.2 if "bad" in review_text.lower() or "slow" in review_text.lower() else 0.85

        event = Interaction(
            user=user.id,
            item=item_id,
            kind=kind,
            round=round_no,
            rating=rating,
            verified=True if kind in {"purchase", "review"} else False,
            gift=gift,
            attentive=True,
            fulfilled=fulfilled,
        )
        platform.observe(event)

        if kind == "purchase" and item.stock > 0:
            item.stock -= 1
            item.popularity += 2
        elif kind in {"click", "like"}:
            item.popularity += 1

        if kind in {"click", "like", "purchase", "reject", "ignore"}:
            platform.catalog.merchants[item.merchant].exposure += 1
            user.recent.append(item.id)
            user.recent_categories.append(item.category)
            user.recent = user.recent[-24:]
            user.recent_categories = user.recent_categories[-24:]

        delta = {"purchase": 0.06, "like": 0.04, "click": 0.015, "reject": -0.05, "ignore": -0.01}.get(kind, 0.0)
        if kind == "review" and rating is not None:
            delta = 0.05 if rating >= 0.6 else -0.07
        user.satisfaction = max(0.0, min(1.0, user.satisfaction + delta))

        if kind == "reject":
            user.last_feedback = "reject"
        elif kind == "review" and rating is not None and rating < 0.4:
            user.last_feedback = "negative_review"
        else:
            user.last_feedback = "positive"

        if platform.use_planning and user.id in platform.planner.facts:
            last_action = (platform.planner.pending.get(user.id) or ["familiar"])[0]
            platform.planner.observe(user.id, last_action, kind in {"click", "like", "purchase"} or (kind == "review" and (rating or 0) >= 0.5))

        merchant_events = []
        if kind == "review" and rating is not None and rating < 0.4:
            item.price = round(max(1.0, item.price * 0.95), 2)
            item.description_version += 1
            item.promo_label = "5% recovery offer"
            platform.catalog.merchants[item.merchant].responses += 1
            merchant_events.append(
                {
                    "kind": "merchant_response",
                    "merchant": item.merchant,
                    "item": item.id,
                    "new_price": item.price,
                    "description_version": item.description_version,
                }
            )

        merchant_report = self.merchant.review_and_act(
            platform.catalog, platform.beliefs, merchant_events, allow_autonomous_action=True
        )
        fairness_audit = self.fairness.audit(platform.catalog)
        return {
            "event": asdict(event),
            "user_satisfaction": round(user.satisfaction, 4),
            "beliefs": platform.beliefs.user_summary(user.id, platform.catalog.categories),
            "merchant_report": merchant_report,
            "fairness_audit": fairness_audit,
        }

    def summarize_round(self, simulator, round_payload: dict) -> dict:
        """Create compact multi-agent commentary for a simulation round."""
        round_no = round_payload["summary"]["round"]
        user_lines = [
            self.user_persona.react_to_turn(simulator.catalog.users[rec["user"]], rec, simulator.catalog)
            for rec in round_payload["records"]
        ]
        merchant_report = self.merchant.review_and_act(
            simulator.catalog, simulator.platform.beliefs, round_payload["events"], allow_autonomous_action=False
        )
        fairness_audit = self.fairness.audit(simulator.catalog, round_payload["records"])
        return {
            "round": round_no,
            "user_reactions": user_lines,
            "merchant_summary": merchant_report["summary"],
            "fairness_status": fairness_audit["status"],
            "fairness_findings": fairness_audit["findings"],
            "merchant_jain": fairness_audit["merchant_jain"],
            "category_entropy": fairness_audit["category_entropy"],
        }
