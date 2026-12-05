# Dynamic Recommendation Platform with User & Merchant Agents

**Final Implementation Report | Artificial Intelligence — Group 13**

Delivered scope: **All 5 Mandatory Course Modules** — Sign-Aware Graph Search & Constraint Satisfaction, Preference-Aware A* Campaign Planning, Hierarchical Bayesian Uncertainty, Double Q-Learning with UCB Exploration, and Multi-Agent Generative AI with Shopper Authentication & FastAPI Storefront.

## 1. System Architecture & Frontend

The platform runs as a FastAPI web application (`python app.py`) backed by an interactive HTML/CSS/JS storefront (`frontend/`) and `scrypt`/HMAC authentication (`recsys/auth.py`). Each user request passes through an end-to-end integrated pipeline:

1. **Multi-Agent GenAI (`recsys/genai.py`):** `RecommenderAgent` parses natural-language constraints and preferences via a hybrid LLM adapter (Gemini, OpenAI-compatible, Ollama, or zero-credential structured fallback).
2. **Campaign Planning (`recsys/planning.py`):** `CampaignController` runs memoized A* over seven symbolic `Facts` (`known`, `supported`, `introduced`, `compared`, `engaged`, `affordable`, `rested`), skipping redundant clarification stalls when preferences are confident while monitoring cooldowns and dynamic replans.
3. **Sequential RL (`recsys/rl.py`):** Tabular Double `QPolicy` with UCB exploration, visit-decayed learning rates, category-symmetric state encoding, and empirical cold-state priors selects among five ranking strategies (`popular`, `personalized`, `diverse`, `fair`, `explore`).
4. **Graph Search & Soft CSP (`recsys/search.py`):** Sign-aware `RecommendationGraph` BFS builds positive recommendation paths and proximity bonuses; `solve_slate` executes branch-and-bound soft CSP over a representative-preserving 12-item pool without relaxing mandatory constraints.
5. **Bayesian Beliefs (`recsys/uncertainty.py`):** Discounted `BetaBelief` models with hierarchical `(user, item)` residuals estimate preferences, calibrated purchase probabilities, merchant fulfillment reliability, reviewer credibility, and corroborated claim quality.
6. **Coordination & Storefront (`recsys/api.py`, `frontend/`):** `RecommenderAgent`, `UserAgentPersona`, `MerchantAgent`, `FairnessAgent`, and `PlatformCoordinatorAgent` power grounded recommendations, product detail pages, customer reviews, AI Trace inspection, and live fairness monitoring.

## 2. Training & Evaluation Results (12 Held-Out Seeds × 24 Rounds)

- **Trained Policy (`results/policy.json`):** 109 learned state bins across 26,450 Double Q-learning updates (training seeds 500000–500199; evaluation seeds 100–111).
- **Hard-Constraint Integrity:** 0 violations across all 72 evaluated runs.

| Variant | Reward/Turn | Click Rate | Buy Rate | Satisfaction | Retention | Slate Diversity | Seller Fairness | Item HHI | Replans | Violations |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| popular | 0.3375 | 0.2820 | 0.0903 | 0.3659 | 0.7917 | 0.7690 | 0.1979 | 0.1434 | 62.6 | 0 |
| personalized | 0.4941 | 0.3401 | 0.1164 | 0.4822 | 0.9861 | 0.5283 | 0.5294 | 0.0613 | 54.2 | 0 |
| fixed_diversity | 0.6391 | 0.3470 | 0.1065 | 0.4437 | 1.0000 | 0.6628 | 0.7882 | 0.0460 | 47.2 | 0 |
| learned | 0.6550 | 0.3724 | 0.1147 | 0.4948 | 0.9722 | 0.5830 | 0.8762 | 0.0441 | 40.0 | 0 |
| no_planning | 0.7785 | 0.4029 | 0.1225 | 0.5125 | 0.9722 | 0.5342 | 0.7901 | 0.0360 | 0.0 | 0 |
| no_belief_updates | 0.5460 | 0.3324 | 0.0979 | 0.3974 | 0.9167 | 0.6054 | 0.9469 | 0.0578 | 53.2 | 0 |

![Reward Comparison](../results/charts/reward_comparison.svg)

![Satisfaction Trajectory](../results/charts/satisfaction_trajectory.svg)

### Key Measured Takeaways
- **Learned vs. Fixed Baselines:** `learned` achieves 0.6550 reward/turn vs. 0.3375 (`popular`), 0.4941 (`personalized`), and 0.6391 (`fixed_diversity`), with 0.8762 seller fairness and 0.9722 user retention. Paired reward difference vs. `fixed_diversity` is 0.0158 (approx. 95% CI [-0.0146, 0.0462]).
- **Campaign Planning Contribution:** Paired reward difference vs. `no_planning` (0.7785) is -0.1235 (approx. 95% CI [-0.1645, -0.0825]), while planning raises seller fairness (0.8762 vs. 0.7901) and adapts to dynamic budget, interest, promo, and rejection shifts.
- **Belief Adaptation:** Disabling Bayesian belief updates (`no_belief_updates`) lowers click rate (0.3324 vs. 0.3724), satisfaction (0.3974 vs. 0.4948), and reward/turn (0.5460).

## 3. Limitations & References
- Synthetic catalog (6 users, 5+1 merchants, 40+4 items) and simulated response rules; not validated on real user logs.
- Jin et al. (2025), *Beyond Static Testbeds: An Interaction-Centric Agent Simulation Platform for Dynamic Recommender Systems*, EMNLP.
- Wang et al. (2025), *Tunable LLM-based Proactive Recommendation Agent*, ACL.
- Zhang et al. (2025), *Leveraging Unpaired Feedback for Long-Term LLM-based Recommendation Tuning*, EMNLP Findings.
