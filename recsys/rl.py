"""Tabular Double Q-learning with UCB exploration over five recommendation strategies."""
from collections import Counter
from pathlib import Path
import json
import math
import random

STRATEGIES = ("popular", "personalized", "diverse", "fair", "explore")
_INTENT_GROUPS = {
    "familiar": 0,
    "compare": 0,
    "merchant_promotion": 0,
    "introduce_category": 1,
    "lower_cost_alternative": 2,
}


def encode_state(user, catalog, beliefs, intent="familiar") -> str:
    """Encode public observed platform signals into a category-symmetric discrete RL key."""
    beliefs.ensure_user(user.id, user.declared_category)
    means = [beliefs.preferences[user.id, c].mean for c in catalog.categories]
    multi_interest = int(sum(m > 0.54 for m in means) >= 2)
    uncertain = int(
        sum(beliefs.preferences[user.id, c].std for c in catalog.categories) / len(means) > 0.17
    )
    recent = user.recent_categories[-4:]
    repetitive = int(bool(recent) and max(Counter(recent).values()) >= 3)
    satisfaction = 0 if user.satisfaction < 0.4 else (1 if user.satisfaction < 0.7 else 2)
    budget_tier = 0 if user.budget < 25 else 1
    exposure = [m.exposure for m in catalog.merchants.values()]
    imbalanced = int(max(exposure, default=0) > 2 * (sum(exposure) / max(1, len(exposure)) + 1))
    has_promo = int(any(i.promo_label and i.stock > 0 for i in catalog.items.values()))
    intent_group = _INTENT_GROUPS.get(intent, 0)
    return ":".join(
        map(
            str,
            (
                multi_interest,
                uncertain,
                satisfaction,
                budget_tier,
                repetitive,
                imbalanced,
                has_promo,
                intent_group,
            ),
        )
    )


class QPolicy:
    """Tabular Q-learning / Double Q-learning policy with UCB exploration and empirical priors."""

    def __init__(self, seed: int = 7, alpha: float = 0.14, gamma: float = 0.90):
        self.q: dict[str, list[float]] = {}
        self.q_a: dict[str, list[float]] = {}
        self.q_b: dict[str, list[float]] = {}
        self.visits: dict[str, list[int]] = {}
        self.action_priors: list[float] = [0.0] * len(STRATEGIES)
        self._action_totals: list[float] = [0.0] * len(STRATEGIES)
        self._action_counts: list[int] = [0] * len(STRATEGIES)
        self.rng = random.Random(seed)
        self.alpha, self.gamma = alpha, gamma
        self.metadata: dict = {}

    def choose(self, state: str, epsilon: float = 0.0, ucb_c: float = 0.0) -> int:
        if epsilon > 0.0 and self.rng.random() < epsilon:
            return self.rng.randrange(len(STRATEGIES))
        if state not in self.q:
            if ucb_c > 0.0:
                return self.rng.randrange(len(STRATEGIES))
            if any(self.action_priors):
                return max(range(len(STRATEGIES)), key=lambda a: (self.action_priors[a], -a))
            return STRATEGIES.index("personalized")
        row = self.q[state]
        if ucb_c > 0.0:
            visits = self.visits.get(state, [0] * len(STRATEGIES))
            total_visits = sum(visits) + 1
            return max(
                range(len(row)),
                key=lambda a: (
                    row[a] + ucb_c * math.sqrt(math.log(total_visits + 1.0) / (visits[a] + 1.0)),
                    -a,
                ),
            )
        return max(range(len(row)), key=lambda a: (row[a], -a))

    def update(
        self,
        state: str,
        action: int,
        reward: float,
        next_state: str,
        terminal: bool = False,
        elapsed: int = 1,
    ) -> None:
        row = self.q.setdefault(state, [0.0] * len(STRATEGIES))
        visits = self.visits.setdefault(state, [0] * len(STRATEGIES))
        bootstrap = 0.0 if terminal else (self.gamma**elapsed) * max(self.q.get(next_state, [0.0] * len(STRATEGIES)))
        target = reward + bootstrap
        row[action] += self.alpha * (target - row[action])
        visits[action] += 1

    def update_double(
        self,
        state: str,
        action: int,
        reward: float,
        next_state: str,
        terminal: bool = False,
        elapsed: int = 1,
    ) -> None:
        """Double Q-learning update with visit-decayed step size to reduce maximization bias."""
        qa = self.q_a.setdefault(state, [0.0] * len(STRATEGIES))
        qb = self.q_b.setdefault(state, [0.0] * len(STRATEGIES))
        row = self.q.setdefault(state, [0.0] * len(STRATEGIES))
        visits = self.visits.setdefault(state, [0] * len(STRATEGIES))
        lr = max(0.025, self.alpha / (1.0 + 0.02 * visits[action]))

        if self.rng.random() < 0.5:
            if terminal:
                bootstrap = 0.0
            else:
                next_qa = self.q_a.get(next_state, [0.0] * len(STRATEGIES))
                next_qb = self.q_b.get(next_state, [0.0] * len(STRATEGIES))
                best_next = max(range(len(STRATEGIES)), key=lambda a: (next_qa[a], -a))
                bootstrap = (self.gamma**elapsed) * next_qb[best_next]
            qa[action] += lr * (reward + bootstrap - qa[action])
        else:
            if terminal:
                bootstrap = 0.0
            else:
                next_qa = self.q_a.get(next_state, [0.0] * len(STRATEGIES))
                next_qb = self.q_b.get(next_state, [0.0] * len(STRATEGIES))
                best_next = max(range(len(STRATEGIES)), key=lambda a: (next_qb[a], -a))
                bootstrap = (self.gamma**elapsed) * next_qa[best_next]
            qb[action] += lr * (reward + bootstrap - qb[action])

        row[action] = 0.5 * (qa[action] + qb[action])
        visits[action] += 1
        self._action_totals[action] += reward
        self._action_counts[action] += 1
        self.action_priors = [
            (self._action_totals[a] / self._action_counts[a]) if self._action_counts[a] else 0.0
            for a in range(len(STRATEGIES))
        ]

    def save(self, path: str | Path) -> None:
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        Path(path).write_text(
            json.dumps(
                {
                    "algorithm": "double_q_learning_ucb",
                    "alpha": self.alpha,
                    "gamma": self.gamma,
                    "strategies": STRATEGIES,
                    "action_priors": self.action_priors,
                    "q": self.q,
                    "visits": self.visits,
                    "metadata": self.metadata,
                },
                indent=2,
            )
            + "\n"
        )

    @classmethod
    def load(cls, path: str | Path) -> "QPolicy":
        d = json.loads(Path(path).read_text())
        if tuple(d["strategies"]) != STRATEGIES:
            raise ValueError("Incompatible policy action space")
        obj = cls(alpha=d["alpha"], gamma=d["gamma"])
        obj.q, obj.visits, obj.metadata = d["q"], d["visits"], d.get("metadata", {})
        obj.action_priors = d.get("action_priors", [0.0] * len(STRATEGIES))
        return obj
