"""Tabular off-policy Q-learning over five recommendation strategies."""
from collections import Counter
from pathlib import Path
import json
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
    """Encode public observed platform signals into a compact discrete Q-learning key."""
    beliefs.ensure_user(user.id, user.declared_category)
    means = [beliefs.preferences[user.id, c].mean for c in catalog.categories]
    favorite = max(range(len(means)), key=lambda n: means[n])
    uncertain = int(
        sum(beliefs.preferences[user.id, c].std for c in catalog.categories) / len(means) > 0.17
    )
    recent = user.recent_categories[-4:]
    repetitive = int(bool(recent) and max(Counter(recent).values()) >= 3)
    satisfaction = 0 if user.satisfaction < 0.4 else (1 if user.satisfaction < 0.7 else 2)
    budget_tier = 0 if user.budget < 25 else 1
    exposure = [m.exposure for m in catalog.merchants.values()]
    imbalanced = int(max(exposure, default=0) > 2 * (sum(exposure) / max(1, len(exposure)) + 1))
    popularity = [i.popularity for i in catalog.items.values()]
    concentrated = int(max(popularity, default=0) / max(1, sum(popularity)) > 0.15)
    intent_group = _INTENT_GROUPS.get(intent, 0)
    return ":".join(
        map(
            str,
            (
                favorite,
                uncertain,
                satisfaction,
                budget_tier,
                repetitive,
                imbalanced,
                concentrated,
                intent_group,
            ),
        )
    )


class QPolicy:
    """Tabular epsilon-greedy Q-learning policy over ranking strategies."""

    def __init__(self, seed: int = 7, alpha: float = 0.12, gamma: float = 0.90):
        self.q: dict[str, list[float]] = {}
        self.visits: dict[str, list[int]] = {}
        self.rng = random.Random(seed)
        self.alpha, self.gamma = alpha, gamma
        self.metadata: dict = {}

    def choose(self, state: str, epsilon: float = 0.0) -> int:
        if epsilon > 0.0 and self.rng.random() < epsilon:
            return self.rng.randrange(len(STRATEGIES))
        if state not in self.q:
            return STRATEGIES.index("personalized")
        row = self.q[state]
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

    def save(self, path: str | Path) -> None:
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        Path(path).write_text(
            json.dumps(
                {
                    "algorithm": "tabular_q_learning",
                    "alpha": self.alpha,
                    "gamma": self.gamma,
                    "strategies": STRATEGIES,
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
        return obj
