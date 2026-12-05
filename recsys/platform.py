"""Integration: planner -> Q strategy -> cached graph -> beliefs -> CSP -> trace."""
from dataclasses import asdict
from .models import Catalog, Interaction
from .planning import CampaignController
from .rl import QPolicy, STRATEGIES, encode_state
from .search import Constraints, RecommendationGraph, hard_reasons, solve_slate
from .uncertainty import BeliefModel


class Platform:
    """Integrates planning, RL strategy selection, graph search, Bayesian beliefs, and CSP."""

    def __init__(
        self,
        catalog: Catalog,
        policy: QPolicy | None = None,
        approach: str = "learned",
        planning: bool = True,
        uncertainty: bool = True,
    ):
        self.catalog = catalog
        self.policy = policy or QPolicy()
        self.approach = approach
        self.beliefs = BeliefModel(catalog)
        self.planner = CampaignController()
        self.use_planning = planning
        self.use_uncertainty = uncertainty
        self._graph: RecommendationGraph | None = None
        self._graph_signature: tuple | None = None

    def _get_graph(self) -> RecommendationGraph:
        signature = (
            len(self.catalog.items),
            len(self.catalog.users),
            tuple((u.id, u.declared_category) for u in self.catalog.users.values()),
        )
        if self._graph is None or self._graph_signature != signature:
            self._graph = RecommendationGraph(self.catalog)
            self._graph_signature = signature
        return self._graph

    def invalidate_graph(self) -> None:
        self._graph = None

    def context(self, user, intent: str) -> str:
        return encode_state(user, self.catalog, self.beliefs, intent)

    def recommend(
        self,
        user,
        epsilon: float = 0.0,
        constraints_override: Constraints | None = None,
        strategy_override: str | None = None,
        pool_limit: int | None = 12,
        allow_info_actions: bool = True,
        ucb_c: float = 0.0,
    ) -> dict:
        self.beliefs.ensure_user(user.id, user.declared_category)
        recent = user.recent_categories[-4:]
        fatigue = len(recent) == 4 and len(set(recent)) == 1 and user.satisfaction < 0.42
        promotion_available = any(i.promo_label and i.stock > 0 for i in self.catalog.items.values())
        means = sorted(
            (self.beliefs.preferences[user.id, c].mean for c in self.catalog.categories),
            reverse=True,
        )
        preference_confident = bool(user.declared_category) and (
            (means[0] - means[-1]) >= 0.06 or user.turns == 0
        )
        if user.last_feedback in {"reject", "negative_review"} and means[0] < 0.48:
            preference_confident = False
        intent = (
            self.planner.next_action(
                user,
                fatigue,
                promotion_available=promotion_available,
                preference_confident=preference_confident,
            )
            if self.use_planning
            else "familiar"
        )
        if not allow_info_actions and intent in {"ask_preference", "wait"}:
            intent = "familiar"

        state = self.context(user, intent)
        chosen_approach = strategy_override or self.approach
        if chosen_approach == "learned":
            action = self.policy.choose(state, epsilon, ucb_c=ucb_c)
            strategy = STRATEGIES[action]
        else:
            strategy = chosen_approach
            action = STRATEGIES.index(strategy)

        if intent in {"ask_preference", "wait"}:
            most_uncertain = max(
                self.catalog.categories,
                key=lambda c: self.beliefs.preferences[user.id, c].std,
            )
            return {
                "intent": intent,
                "strategy": strategy,
                "state": state,
                "action_index": action,
                "target_category": most_uncertain,
                "items": [],
                "status": "information_action",
                "plan": self.planner.last_trace.get(user.id, {}),
            }

        paths = self._get_graph().retrieve(user.id)
        candidates = [self.catalog.items[item_id] for item_id in paths]
        scores, predictions = {}, {}
        max_pop = max((i.popularity for i in self.catalog.items.values()), default=0) + 1
        min_exposure = min((m.exposure for m in self.catalog.merchants.values()), default=0)
        favorite = max(
            self.catalog.categories,
            key=lambda c: self.beliefs.preferences[user.id, c].mean,
        )

        for item in candidates:
            p = self.beliefs.predict(user, item)
            predictions[item.id] = p
            cat_fatigue = user.recent_categories[-6:].count(item.category) * 0.045
            repetition = user.recent[-8:].count(item.id) * 0.16 + cat_fatigue
            popularity = (item.popularity + 1) / max_pop
            fair = 1 / (1 + self.catalog.merchants[item.merchant].exposure - min_exposure)
            novelty = float(item.category not in user.recent_categories[-6:])
            hops = max(1, len(paths[item.id]) - 1)
            proximity = 1.0 / hops
            risk = p["risk_lower_bound"] if self.use_uncertainty else 0.5
            eff_pref = p.get("effective_preference", p["preference"]) if self.use_uncertainty else 0.5
            relevance = (
                p["purchase_probability"] * 2.4
                + 0.35 * eff_pref
                + 0.25 * risk
                + 0.20 * p["quality"]
                + 0.12 * proximity
            )
            choices = {
                "popular": popularity,
                "personalized": relevance - repetition,
                "diverse": relevance + 0.4 * novelty - repetition,
                "fair": relevance + 0.45 * fair - repetition,
                "explore": relevance + 1.5 * p["uncertainty"] + 0.2 * novelty - repetition,
            }
            score = choices[strategy]
            if chosen_approach == "popular":
                score = popularity
            elif chosen_approach == "personalized":
                score = p["purchase_probability"]
            elif intent == "introduce_category":
                score += 0.20 * float(item.category != favorite)
            elif intent == "lower_cost_alternative":
                score += 0.35 * (1 - item.price / max(1, user.budget))
            elif intent == "compare":
                score += 0.15 * float(item.category != favorite) + 0.15 * p["quality"]
            elif intent == "merchant_promotion":
                score += 0.25 * float(bool(item.promo_label)) + 0.20 * fair
            elif intent == "familiar":
                score += 0.12 * float(item.category == favorite)
            scores[item.id] = score

        if constraints_override is not None:
            constraints = constraints_override
        elif chosen_approach in {"popular", "personalized"}:
            constraints = Constraints(diversity_weight=0.0, fairness_weight=0.0)
        else:
            constraints = Constraints(
                diversity_weight=0.55 if strategy == "diverse" else (0.30 if intent == "compare" else (0.20 if strategy in {"fair", "explore"} else 0.0)),
                fairness_weight=0.55 if strategy == "fair" else (0.25 if intent in {"compare", "merchant_promotion"} else 0.18),
            )

        slate_candidates = candidates
        if chosen_approach not in {"popular", "personalized"}:
            # Deduplicate identical product titles across sellers when enough unique feasible products exist.
            best_by_title: dict[str, object] = {}
            feasible_by_title: dict[str, object] = {}
            for cand in sorted(candidates, key=lambda i: (-scores[i.id], i.id)):
                title_key = cand.name.strip().lower()
                best_by_title.setdefault(title_key, cand)
                if not hard_reasons(cand, user, constraints):
                    feasible_by_title.setdefault(title_key, cand)
            if len(feasible_by_title) >= constraints.size:
                keep_ids = {i.id for i in feasible_by_title.values()} | {
                    i.id for i in candidates if hard_reasons(i, user, constraints)
                }
                slate_candidates = [i for i in candidates if i.id in keep_ids]

        result = solve_slate(slate_candidates, user, scores, constraints, self.catalog, pool_limit=pool_limit)
        # Order chosen CSP slate to place highest immediate conversion candidate at rank 1.
        if chosen_approach in {"popular", "personalized"}:
            result.items.sort(key=lambda i: (-scores[i.id], i.id))
        else:
            result.items.sort(
                key=lambda i: (
                    -(
                        predictions[i.id]["purchase_probability"] * 2.2
                        + predictions[i.id].get("effective_preference", predictions[i.id]["preference"])
                        - 0.15 * user.recent[-8:].count(i.id)
                    ),
                    -scores[i.id],
                    i.id,
                )
            )
        return {
            "intent": intent,
            "strategy": strategy,
            "state": state,
            "action_index": action,
            "favorite_category": favorite,
            "items": [i.id for i in result.items],
            "status": result.status,
            "constraints": asdict(constraints),
            "slate": {**asdict(result), "items": [i.id for i in result.items]},
            "paths": {i.id: paths[i.id] for i in result.items},
            "predictions": {i.id: predictions[i.id] for i in result.items},
            "explanations": {
                i.id: (
                    f"{strategy} strategy; {intent} campaign action; "
                    f"estimated purchase={predictions[i.id]['purchase_probability']:.3f}; "
                    f"price={i.price:.2f} within budget={user.budget:.2f}."
                )
                for i in result.items
            },
            "plan": self.planner.last_trace.get(user.id, {}),
        }

    def observe(self, event: Interaction) -> None:
        self.catalog.interactions.append(event)
        if self._graph is not None:
            if len(self.catalog.interactions) <= 100:
                self._graph.add_interaction(event)
            else:
                self._graph = None
        if self.use_uncertainty:
            self.beliefs.observe(event, self.catalog.items[event.item])
