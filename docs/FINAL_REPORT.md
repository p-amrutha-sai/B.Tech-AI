# Dynamic Recommendation Platform with User & Merchant Agents

**Final Implementation Report | Artificial Intelligence — Group 13**

Delivered scope: **All 5 Mandatory Course Modules** — Search & Constraint Satisfaction (Module 1), Recommendation Planning (Module 2), Reasoning under Uncertainty (Module 3), Sequential Q-Learning (Module 4), and Multi-Agent Generative AI with a FastAPI Web Frontend (Module 5).

## 1. System Architecture & Frontend

The platform runs as a FastAPI web application (`python app.py` or `python -m recsys`) backed by an interactive HTML/CSS/JS frontend (`frontend/`). Each user request passes through an end-to-end integrated pipeline:

1. **Module 5 (`recsys/genai.py`):** `RecommenderAgent` parses natural-language constraints and preferences via a hybrid LLM adapter (Gemini, OpenAI-compatible, Ollama, or zero-credential structured fallback).
2. **Module 2 (`recsys/planning.py`):** `CampaignController` runs memoized A* over seven symbolic `Facts` (`known`, `supported`, `introduced`, `compared`, `engaged`, `affordable`, `rested`) with execution monitoring, cooldowns on failed exploratory steps, and steady-state completion.
3. **Module 4 (`recsys/rl.py`):** Tabular `QPolicy` selects among five ranking strategies (`popular`, `personalized`, `diverse`, `fair`, `explore`) based on compact observed state bins.
4. **Module 1 (`recsys/search.py`):** Cached `RecommendationGraph` BFS generates shortest recommendation paths; `solve_slate` executes branch-and-bound soft CSP over a representative-preserving 12-item pool without relaxing mandatory constraints.
5. **Module 3 (`recsys/uncertainty.py`):** Discounted `BetaBelief` models estimate user-category preferences, purchase propensity, merchant fulfillment reliability, reviewer credibility, and corroborated merchant-claim quality.
6. **Module 5 Coordination:** `RecommenderAgent` generates explanations grounded strictly in Modules 1–4 outputs, while `UserAgentPersona`, `MerchantAgent`, `FairnessAgent`, and `PlatformCoordinatorAgent` manage multi-agent responses and fairness monitoring.

## 2. Training & Evaluation Results (12 Held-Out Seeds × 24 Rounds)

- **Trained Policy (`results/policy.json`):** 157 learned state bins across 24,638 Q-learning updates (training seeds 500000–500199; evaluation seeds 100–111).
- **Hard-Constraint Integrity:** 0 violations across all 72 evaluated runs.

| Variant | Reward/Turn | Click Rate | Buy Rate | Satisfaction | Retention | Slate Diversity | Merchant Jain | Item HHI | Replans | Violations |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| popular | 0.3375 | 0.2820 | 0.0903 | 0.3659 | 0.7917 | 0.7690 | 0.1979 | 0.1434 | 62.6 | 0 |
| personalized | 0.4941 | 0.3401 | 0.1164 | 0.4822 | 0.9861 | 0.5283 | 0.5294 | 0.0613 | 54.2 | 0 |
| fixed_diversity | 0.6391 | 0.3470 | 0.1065 | 0.4437 | 1.0000 | 0.6628 | 0.7882 | 0.0460 | 47.2 | 0 |
| learned | 0.6611 | 0.3688 | 0.1116 | 0.4827 | 0.9722 | 0.6085 | 0.8851 | 0.0422 | 46.5 | 0 |
| no_planning | 0.7706 | 0.3985 | 0.1203 | 0.5020 | 0.9722 | 0.5566 | 0.7269 | 0.0372 | 0.0 | 0 |
| no_belief_updates | 0.5714 | 0.3282 | 0.1019 | 0.3919 | 0.9444 | 0.6750 | 0.8584 | 0.0500 | 51.8 | 0 |

![Reward Comparison](../results/charts/reward_comparison.svg)

![Satisfaction Trajectory](../results/charts/satisfaction_trajectory.svg)

### Key Measured Takeaways
- **Learned vs. Fixed Baselines:** `learned` achieves 0.6611 reward/turn vs. 0.3375 (`popular`) and 0.4941 (`personalized`), with 0.8851 merchant exposure equality (Jain) and 0.9722 user retention. Paired difference vs. `fixed_diversity` is 0.0220 (approx. 95% CI [-0.0250, 0.0689]).
- **Planning Trade-off:** `no_planning` achieves 0.7706 reward/turn (`satisfaction` paired delta [-0.0398, 0.0013]) because clarification (`ask_preference`) and `wait` turns carry negative immediate rewards, whereas planning improves merchant coverage (`merchant_jain` 0.8851 vs. 0.7269) and handles budget/interest/rejection replans dynamically.
- **Belief Adaptation:** Disabling Bayesian belief updates (`no_belief_updates`) lowers click rate (0.3282 vs. 0.3688), satisfaction (0.3919 vs. 0.4827), and reward/turn (0.5714).

## 3. Limitations & References
- Synthetic catalog (6 users, 5+1 merchants, 40+4 items) and simulated response rules; not validated on real user logs.
- Jin et al. (2025), *Beyond Static Testbeds: An Interaction-Centric Agent Simulation Platform for Dynamic Recommender Systems*, EMNLP.
- Wang et al. (2025), *Tunable LLM-based Proactive Recommendation Agent*, ACL.
- Zhang et al. (2025), *Leveraging Unpaired Feedback for Long-Term LLM-based Recommendation Tuning*, EMNLP Findings.
