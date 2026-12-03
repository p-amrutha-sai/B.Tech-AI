"""Discounted Beta evidence models; noisy actions carry fractional evidence."""
from dataclasses import dataclass
import math
from .models import Catalog, Interaction, Item, User


@dataclass
class BetaBelief:
    alpha: float = 2.0
    beta: float = 2.0
    prior_alpha: float = 2.0
    prior_beta: float = 2.0

    @property
    def mean(self) -> float:
        return self.alpha / (self.alpha + self.beta)

    @property
    def std(self) -> float:
        n = self.alpha + self.beta
        return math.sqrt(self.alpha * self.beta / (n * n * (n + 1)))

    def update(self, success: float, weight: float = 1.0) -> None:
        if not 0 <= success <= 1 or weight < 0:
            raise ValueError("Invalid fractional evidence")
        self.alpha += success * weight
        self.beta += (1 - success) * weight

    def decay(self, factor: float = 0.97) -> None:
        self.alpha = self.prior_alpha + factor * (self.alpha - self.prior_alpha)
        self.beta = self.prior_beta + factor * (self.beta - self.prior_beta)

    def summary(self) -> dict:
        # A normal approximation is disclosed; not an exact Beta interval.
        return {
            "mean": round(self.mean, 4),
            "std": round(self.std, 4),
            "approx_95_interval": [
                round(max(0.0, self.mean - 1.96 * self.std), 4),
                round(min(1.0, self.mean + 1.96 * self.std), 4),
            ],
            "evidence_mass": round(self.alpha + self.beta, 3),
        }


class BeliefModel:
    """Maintains discounted Beta beliefs over preferences, purchase propensity, and trust."""

    _SIGNAL_EVIDENCE = {
        "browse": (0.55, 0.1),
        "click": (0.7, 0.35),
        "like": (0.9, 0.8),
        "purchase": (0.9, 1.0),
        "reject": (0.05, 0.9),
        "ignore": (0.4, 0.08),
    }

    def __init__(self, catalog: Catalog, decay: float = 0.97):
        self.decay_factor = decay
        self.categories = list(catalog.categories)
        self.preferences: dict[tuple[str, str], BetaBelief] = {}
        self.purchase: dict[tuple[str, str], BetaBelief] = {}
        self.reliability = {m: BetaBelief(3, 2, 3, 2) for m in catalog.merchants}
        self.claims = {m: BetaBelief() for m in catalog.merchants}
        self.reviewers: dict[str, BetaBelief] = {}
        self.fulfillment_evidence_seen: set[tuple[str, str, int]] = set()
        for user in catalog.users.values():
            self.ensure_user(user.id, user.declared_category)

    def ensure_user(self, user_id: str, declared_category: str) -> None:
        """Initialize Beta priors for a user if not already tracked."""
        for category in self.categories:
            if (user_id, category) not in self.preferences:
                prior = (3.0, 2.0) if category == declared_category else (2.0, 2.0)
                self.preferences[user_id, category] = BetaBelief(*prior, *prior)
                self.purchase[user_id, category] = BetaBelief(1.5, 5.5, 1.5, 5.5)

    def new_merchant(self, merchant_id: str) -> None:
        self.reliability.setdefault(merchant_id, BetaBelief(3, 2, 3, 2))
        self.claims.setdefault(merchant_id, BetaBelief())

    def tick(self) -> None:
        for group in (self.preferences, self.purchase, self.reliability, self.claims, self.reviewers):
            for belief in group.values():
                belief.decay(self.decay_factor)

    def predict(self, user: User, item: Item) -> dict:
        self.ensure_user(user.id, user.declared_category)
        self.new_merchant(item.merchant)
        pref = self.preferences[user.id, item.category]
        propensity = self.purchase[user.id, item.category]
        reliability = self.reliability[item.merchant]
        # Claim quality is shrunk towards 0.5 according to independently
        # observed claim credibility. Merchant text alone never updates trust.
        credibility = self.claims[item.merchant].mean
        quality = 0.5 + credibility * (item.claimed_quality - 0.5)
        affordability = max(0.1, 1 - 0.55 * item.price / max(1, user.budget))
        probability = (
            propensity.mean
            * (0.5 + pref.mean)
            * (0.5 + reliability.mean)
            * (0.7 + 0.6 * quality)
            * affordability
        )
        return {
            "preference": pref.mean,
            "uncertainty": pref.std,
            "purchase_probability": min(0.95, max(0.01, probability)),
            "reliability": reliability.mean,
            "quality": quality,
            "claim_credibility": credibility,
            "description_version": item.description_version,
            "risk_lower_bound": max(0.0, pref.mean - pref.std),
        }

    def clarify(self, user: User, category: str, interest: float) -> None:
        self.ensure_user(user.id, user.declared_category)
        self.preferences[user.id, category].update(interest, 2.0)

    def observe(self, event: Interaction, item: Item) -> None:
        self.ensure_user(event.user, item.category)
        self.new_merchant(item.merchant)
        pref = self.preferences[event.user, item.category]
        purchase = self.purchase[event.user, item.category]
        if event.kind in self._SIGNAL_EVIDENCE:
            value, weight = self._SIGNAL_EVIDENCE[event.kind]
            if event.kind == "purchase" and event.gift:
                weight *= 0.15
            if event.kind == "ignore" and event.attentive is False:
                weight = 0.0
            pref.update(value, weight)
        if event.kind in {"click", "like", "purchase", "reject", "ignore"}:
            # Purchase is known even when silence is ambiguous about preference.
            purchase.update(float(event.kind == "purchase"), 0.7)
        transaction_key = (event.user, event.item, event.round)
        if event.fulfilled is not None and transaction_key not in self.fulfillment_evidence_seen:
            self.reliability[item.merchant].update(float(event.fulfilled), 1.0)
            self.fulfillment_evidence_seen.add(transaction_key)
        if event.kind == "review" and event.rating is not None:
            if not 0 <= event.rating <= 1:
                raise ValueError("Review ratings are normalized to [0,1]")
            reviewer = self.reviewers.setdefault(event.user, BetaBelief())
            weight = (1.0 if event.verified else 0.15) * reviewer.mean
            if event.gift:
                weight *= 0.15
            pref.update(event.rating, weight)
            # Compare reviews with separately observed fulfillment, when known.
            # Without corroboration reviewer reputation does not self-reinforce.
            if event.fulfilled is not None:
                reviewer.update(1 - abs(event.rating - float(event.fulfilled)), 0.5)
                self.claims[item.merchant].update(1 - abs(item.claimed_quality - event.rating), weight)

    def user_summary(self, user_id: str, categories: list[str]) -> dict:
        return {c: self.preferences[user_id, c].summary() for c in categories}
