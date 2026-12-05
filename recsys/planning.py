"""A* over symbolic campaign states, with monitored execution and replanning."""
from dataclasses import asdict, dataclass
from functools import lru_cache
from heapq import heappop, heappush
from itertools import count


@dataclass(frozen=True)
class Facts:
    known: bool = False
    supported: bool = False
    introduced: bool = False
    compared: bool = False
    engaged: bool = False
    affordable: bool = True
    rested: bool = True


@dataclass(frozen=True)
class Action:
    name: str
    requires: tuple[str, ...]
    effects: tuple[str, ...]
    cost: float

    def applicable(self, state: Facts) -> bool:
        return all(getattr(state, key) for key in self.requires) and any(
            not getattr(state, key) for key in self.effects
        )

    def apply(self, state: Facts) -> Facts:
        values = asdict(state)
        values.update({key: True for key in self.effects})
        return Facts(**values)


ACTIONS = (
    Action("ask_preference", (), ("known",), 0.8),
    Action("lower_cost_alternative", ("known",), ("affordable",), 0.7),
    Action("wait", (), ("rested",), 0.6),
    Action("familiar", ("known", "affordable", "rested"), ("supported", "engaged"), 1.0),
    Action("merchant_promotion", ("known", "affordable", "rested"), ("supported", "engaged"), 1.05),
    Action("introduce_category", ("known", "supported", "affordable", "rested"), ("introduced", "engaged"), 1.2),
    Action("compare", ("known", "introduced", "affordable", "rested"), ("compared",), 0.9),
)
ACTION_MAP = {a.name: a for a in ACTIONS}


def goal(state: Facts) -> bool:
    return all(asdict(state).values())


@lru_cache(maxsize=None)
def _plan_campaign_cached(initial: Facts) -> tuple[tuple[str, ...], float | None, int, str]:
    """Memoized A* search over the small deterministic symbolic campaign space."""
    def heuristic(state: Facts) -> float:
        missing = sum(not v for v in asdict(state).values())
        return 0.6 * ((missing + 1) // 2)

    serial = count()
    frontier = [(heuristic(initial), 0.0, next(serial), initial, ())]
    costs = {initial: 0.0}
    expanded = 0
    while frontier:
        _, cost, _, state, sequence = heappop(frontier)
        if cost > costs[state]:
            continue
        expanded += 1
        if goal(state):
            return sequence, round(cost, 3), expanded, "reached"
        for action in ACTIONS:
            if not action.applicable(state):
                continue
            successor = action.apply(state)
            next_cost = cost + action.cost
            if next_cost < costs.get(successor, float("inf")):
                costs[successor] = next_cost
                heappush(
                    frontier,
                    (next_cost + heuristic(successor), next_cost, next(serial), successor, sequence + (action.name,)),
                )
    return (), None, expanded, "unreachable"


def plan_campaign(initial: Facts) -> dict:
    """Optimal in the small deterministic abstraction, not in the real world.

    h = 0.6 * ceil(missing / 2) is admissible: every action costs >= 0.6 and
    changes at most two false goal facts. Observations may invalidate effects.
    """
    actions, cost, expanded, status = _plan_campaign_cached(initial)
    result = {
        "actions": list(actions),
        "cost": cost,
        "expanded": expanded,
        "initial": asdict(initial),
        "goal": "all seven campaign facts true",
    }
    if status != "reached":
        result["status"] = status
    return result


class CampaignController:
    """Monitors user signals and replans when preconditions or beliefs change."""

    def __init__(self):
        self.facts: dict[str, Facts] = {}
        self.pending: dict[str, list[str]] = {}
        self.snapshots: dict[str, tuple[float, str]] = {}
        self.replans: list[dict] = []
        self.last_trace: dict[str, dict] = {}
        self.cooldowns: dict[str, int] = {}

    def next_action(
        self,
        user,
        fatigue: bool = False,
        promotion_available: bool = False,
        preference_confident: bool = False,
    ) -> str:
        state = self.facts.get(user.id, Facts(known=preference_confident))
        previous = self.snapshots.get(user.id)
        reasons = []
        if previous and previous[0] != user.budget:
            state = Facts(**{**asdict(state), "affordable": False, "compared": False})
            reasons.append("budget_change")
        if previous and previous[1] != user.declared_category:
            state = Facts(
                **{
                    **asdict(state),
                    "known": preference_confident,
                    "supported": False,
                    "introduced": False,
                    "compared": False,
                }
            )
            reasons.append("new_interest")
        if user.last_feedback in {"reject", "negative_review"}:
            state = Facts(**{**asdict(state), "supported": False, "engaged": False})
            reasons.append(user.last_feedback)
        if fatigue and state.rested:
            state = Facts(**{**asdict(state), "rested": False})
            reasons.append("fatigue")
        if goal(state):
            # Campaign complete: maintain steady-state engagement until real feedback
            # (budget_change, new_interest, reject, fatigue) triggers a new plan.
            self.facts[user.id] = state
            self.pending[user.id] = []
            self.snapshots[user.id] = (user.budget, user.declared_category)
            return "merchant_promotion" if promotion_available else "familiar"
        pending = self.pending.get(user.id, [])
        if pending and not ACTION_MAP[pending[0]].applicable(state):
            reasons.append("precondition_changed")
        if not pending or reasons:
            trace = plan_campaign(state)
            pending = trace["actions"][:]
            trace["reasons"] = reasons or ["initial_or_observed_effect_failed"]
            trace["user"] = user.id
            self.last_trace[user.id] = trace
            self.replans.append(trace)
        # During cooldown after an unsuccessful exploration/comparison, serve a familiar step
        # without wiping the planned sequence.
        action_name = pending[0] if pending else "wait"
        if self.cooldowns.get(user.id, 0) > 0 and action_name in {"introduce_category", "compare"}:
            self.cooldowns[user.id] -= 1
            action_name = "familiar"
        elif action_name == "familiar" and promotion_available:
            action_name = "merchant_promotion"
        self.facts[user.id] = state
        self.pending[user.id] = pending
        self.snapshots[user.id] = (user.budget, user.declared_category)
        return action_name

    def observe(self, user_id: str, action_name: str, success: bool) -> None:
        if success:
            self.facts[user_id] = ACTION_MAP[action_name].apply(self.facts[user_id])
            pending = self.pending.get(user_id, [])
            if pending and pending[0] == action_name:
                self.pending[user_id] = pending[1:]
            elif pending and pending[0] == "familiar" and action_name == "merchant_promotion":
                self.pending[user_id] = pending[1:]
        else:
            # Do not apply a planned effect when no engagement was observed.
            if action_name in {"introduce_category", "compare"}:
                # Cool down exploration for 2 turns before retrying instead of thrashing replans.
                self.cooldowns[user_id] = 2
            else:
                self.pending[user_id] = []
