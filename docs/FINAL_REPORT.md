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

| Variant | Reward/Turn | Click Rate | Buy Rate | Satisfaction | Retention | Slate Diversity | Merchant Jain | Item HHI | Replans | Violations |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| popular | 0.3391 | 0.2848 | 0.0838 | 0.3646 | 0.7917 | 0.7662 | 0.1970 | 0.1460 | 65.7 | 0 |
| personalized | 0.5722 | 0.3638 | 0.1179 | 0.4844 | 0.9861 | 0.5228 | 0.6073 | 0.0527 | 54.4 | 0 |
| fixed_diversity | 0.6990 | 0.3538 | 0.1043 | 0.4294 | 1.0000 | 0.6653 | 0.8953 | 0.0354 | 51.5 | 0 |
| learned | 0.7524 | 0.3771 | 0.1163 | 0.4697 | 1.0000 | 0.6376 | 0.9827 | 0.0365 | 44.8 | 0 |
| no_planning | 0.8682 | 0.4234 | 0.1289 | 0.5289 | 0.9722 | 0.5695 | 0.9014 | 0.0301 | 0.0 | 0 |
| no_belief_updates | 0.6612 | 0.3518 | 0.1064 | 0.3980 | 0.9444 | 0.6306 | 0.9253 | 0.0474 | 54.0 | 0 |

![Reward Comparison](../results/charts/reward_comparison.svg)

![Satisfaction Trajectory](../results/charts/satisfaction_trajectory.svg)

### Key Measured Takeaways
- **Learned vs. Fixed Baselines:** `learned` achieves 0.7524 reward/turn vs. 0.3391 (`popular`), 0.5722 (`personalized`), and 0.6990 (`fixed_diversity`), with 0.9827 merchant exposure equality (Jain) and 1.0000 user retention. Paired reward difference vs. `fixed_diversity` is 0.0534 (approx. 95% CI [0.0184, 0.0885]).
- **Campaign Planning Contribution:** Paired reward difference vs. `no_planning` (0.8682) is -0.1158 (approx. 95% CI [-0.1585, -0.0731]), while planning raises merchant fairness (`merchant_jain` 0.9827 vs. 0.9014) and adapts to dynamic budget, interest, promo, and rejection shifts.
- **Belief Adaptation:** Disabling Bayesian belief updates (`no_belief_updates`) lowers click rate (0.3518 vs. 0.3771), satisfaction (0.3980 vs. 0.4697), and reward/turn (0.6612).

## 3. Limitations & References
- Synthetic catalog (6 users, 5+1 merchants, 40+4 items) and simulated response rules; not validated on real user logs.
- Jin et al. (2025), *Beyond Static Testbeds: An Interaction-Centric Agent Simulation Platform for Dynamic Recommender Systems*, EMNLP.
- Wang et al. (2025), *Tunable LLM-based Proactive Recommendation Agent*, ACL.
- Zhang et al. (2025), *Leveraging Unpaired Feedback for Long-Term LLM-based Recommendation Tuning*, EMNLP Findings.
