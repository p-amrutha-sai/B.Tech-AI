"""Typed graph BFS followed by bounded-pool, exact soft-CSP slate search."""
from collections import Counter, defaultdict, deque
from dataclasses import dataclass, field
from .models import Catalog, Interaction, Item, User


class RecommendationGraph:
    """Undirected heterogeneous graph linking users, categories, items, merchants, and reviews."""

    def __init__(self, catalog: Catalog):
        self.edges: dict[str, set[str]] = defaultdict(set)
        self._review_count = 0
        for item in catalog.items.values():
            self._link("item:" + item.id, "category:" + item.category)
            self._link("item:" + item.id, "merchant:" + item.merchant)
        for a, b in catalog.related_categories:
            self._link("category:" + a, "category:" + b)
        for user in catalog.users.values():
            self._link("user:" + user.id, "category:" + user.declared_category)
        # Retain the last 100 interactions for compact demonstration graphs.
        for event in catalog.interactions[-100:]:
            self.add_interaction(event)

    def _link(self, a: str, b: str) -> None:
        self.edges[a].add(b)
        self.edges[b].add(a)

    def add_interaction(self, event: Interaction) -> None:
        """Link positive observed interactions (and favorable reviews) into the graph."""
        if event.kind in {"purchase", "like", "click"}:
            self._link("user:" + event.user, "item:" + event.item)
        elif event.kind == "review" and (event.rating is None or event.rating >= 0.5):
            self._link("user:" + event.user, "item:" + event.item)
            review = f"review:{self._review_count}"
            self._review_count += 1
            self._link(review, "user:" + event.user)
            self._link(review, "item:" + event.item)

    def retrieve(self, user_id: str, max_hops: int = 4) -> dict[str, list[str]]:
        """Breadth-first traversal returning shortest paths to reachable items within max_hops."""
        start = "user:" + user_id
        queue = deque([(start, [start])])
        visited, found = {start}, {}
        while queue:
            node, path = queue.popleft()
            if node.startswith("item:"):
                found[node[5:]] = path
            if len(path) - 1 >= max_hops:
                continue
            for neighbor in sorted(self.edges[node]):
                if neighbor not in visited:
                    visited.add(neighbor)
                    queue.append((neighbor, path + [neighbor]))
        return found


@dataclass
class Constraints:
    size: int = 3
    max_recent_repeats: int = 2
    total_budget: float | None = None
    min_categories: int = 2
    min_merchants: int = 2
    diversity_weight: float = 0.5
    fairness_weight: float = 0.35


@dataclass
class SlateResult:
    items: list[Item]
    score: float
    status: str
    explanations: list[str] = field(default_factory=list)
    rejected: dict[str, int] = field(default_factory=dict)
    explored: int = 0
    pool_size: int = 0


def hard_reasons(item: Item, user: User, constraints: Constraints) -> list[str]:
    """Return mandatory constraint violations for a single item-user pair."""
    reasons = []
    if item.price > user.budget:
        reasons.append("over per-item budget")
    if item.stock <= 0:
        reasons.append("out of stock")
    if user.region not in item.regions:
        reasons.append("delivery unavailable")
    if user.allowed_categories and item.category not in user.allowed_categories:
        reasons.append("outside mandatory category allow-list")
    if user.recent[-8:].count(item.id) >= constraints.max_recent_repeats:
        reasons.append("recent repetition limit")
    return reasons


def select_pool(items: list[Item], scores: dict[str, float], catalog: Catalog,
                limit: int = 12) -> list[Item]:
    """Select up to `limit` candidates while preserving category and low-exposure merchant coverage."""
    ordered = sorted(items, key=lambda i: (-scores[i.id], i.id))
    if len(ordered) <= limit:
        return ordered
    chosen: dict[str, Item] = {}

    def add_candidate(candidate: Item | None) -> None:
        if candidate is not None and candidate.id not in chosen and len(chosen) < limit:
            chosen[candidate.id] = candidate

    for item in ordered[:3]:
        add_candidate(item)
    for category in catalog.categories:
        add_candidate(next((i for i in ordered if i.category == category), None))
    for merchant in sorted(catalog.merchants.values(), key=lambda m: (m.exposure, m.id)):
        add_candidate(next((i for i in ordered if i.merchant == merchant.id), None))
    for item in ordered:
        if len(chosen) >= limit:
            break
        add_candidate(item)
    return list(chosen.values())


def solve_slate(items: list[Item], user: User, scores: dict[str, float],
                constraints: Constraints, catalog: Catalog,
                pool_limit: int | None = 12) -> SlateResult:
    """Solve the weighted soft CSP over feasible items using branch-and-bound backtracking."""
    if constraints.size < 1 or constraints.max_recent_repeats < 1:
        raise ValueError("Slate size and repetition limit must be positive")
    rejected: Counter[str] = Counter()
    feasible = []
    for item in items:
        reasons = hard_reasons(item, user, constraints)
        rejected.update(reasons)
        if not reasons:
            feasible.append(item)

    pool = select_pool(feasible, scores, catalog, pool_limit) if pool_limit else sorted(
        feasible, key=lambda i: (-scores[i.id], i.id)
    )
    ordered_pool = sorted(pool, key=lambda i: (-scores[i.id], i.id))
    pool_scores = [scores[i.id] for i in ordered_pool]
    pool_prices = [i.price for i in ordered_pool]
    n_pool = len(ordered_pool)

    # Suffix min prices allow O(1) lower-bound cart-budget pruning.
    min_suffix_price = [0.0] * (n_pool + 1)
    if n_pool:
        min_suffix_price[n_pool] = float("inf")
        for idx in range(n_pool - 1, -1, -1):
            min_suffix_price[idx] = min(pool_prices[idx], min_suffix_price[idx + 1])

    best: list[Item] = []
    best_score, explored = float("-inf"), 0
    target = min(constraints.size, n_pool)
    chosen: list[Item] = []

    def value(score_sum: float) -> float:
        cats = len({i.category for i in chosen})
        merchants = len({i.merchant for i in chosen})
        return (
            score_sum
            - constraints.diversity_weight * max(0, constraints.min_categories - cats)
            - constraints.fairness_weight * max(0, constraints.min_merchants - merchants)
        )

    def visit(start: int, score_sum: float, cost: float) -> None:
        nonlocal best, best_score, explored
        explored += 1
        needed = target - len(chosen)
        if needed == 0:
            score = value(score_sum)
            if score > best_score:
                best = chosen[:]
                best_score = score
            return
        if score_sum + sum(pool_scores[start : start + needed]) <= best_score:
            return
        if constraints.total_budget is not None and cost + needed * min_suffix_price[start] > constraints.total_budget + 1e-9:
            return
        for index in range(start, n_pool - needed + 1):
            item = ordered_pool[index]
            next_cost = cost + pool_prices[index]
            if constraints.total_budget is not None and next_cost > constraints.total_budget + 1e-9:
                continue
            chosen.append(item)
            visit(index + 1, score_sum + pool_scores[index], next_cost)
            chosen.pop()

    # Prefer full slates; fall back to smaller feasible slates when total_budget forces it.
    while target > 0:
        visit(0, 0.0, 0.0)
        if best:
            break
        target -= 1

    explanations = []
    if len(best) < constraints.size:
        explanations.append(f"Only {len(best)}/{constraints.size} items fit the hard constraints.")
    if len({i.category for i in best}) < constraints.min_categories:
        explanations.append("Category diversity target unmet: feasibility or relevance trade-off.")
    if len({i.merchant for i in best}) < constraints.min_merchants:
        explanations.append("Merchant coverage target unmet: feasibility or relevance trade-off.")
    status = "infeasible" if not best else ("tradeoff" if explanations else "satisfied")
    return SlateResult(
        best,
        best_score if best else 0.0,
        status,
        explanations,
        dict(rejected),
        explored,
        n_pool,
    )
