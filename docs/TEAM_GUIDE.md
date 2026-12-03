# Ten-Person Team Guide and Module Walkthrough

This guide maps project modules to responsibilities across the ten-person team and summarizes how the integrated system works. Each member should verify and record their own actual contributions prior to final submission.

## Responsibility Map

| Member | Responsibility | Main Files |
|---|---|---|
| Sushanth | Problem formulation, domain entities, synthetic catalog & assumptions | `recsys/models.py`, `data/catalog.json`, `data/DATA_CARD.md` |
| Sai | Heterogeneous graph representation, cached BFS retrieval & recommendation paths | `recsys/search.py (Graph)` |
| Hari | Soft CSP slate optimization, hard constraints, pool preservation & infeasibility explanations | `recsys/search.py (CSP)` |
| Hema Kiran | A* campaign planning, cooldowns, execution monitoring & replanning | `recsys/planning.py`, `recsys/simulation.py` |
| Pranava Sai | Discounted Beta evidence, fulfillment reliability & corroborated claim credibility | `recsys/uncertainty.py` |
| Kalyan Ram | Tabular Q-learning state encoding, action space, temporal credit & training | `recsys/rl.py`, `recsys/simulation.py` |
| Shubhan | Multi-round user/merchant simulation dynamics, promos, restocks & scenarios | `recsys/simulation.py` |
| Raag | Test suite (unit, integration, GenAI, API), baselines, ablations & evaluation metrics | `tests/test_modules.py`, `recsys/evaluation.py`, `results/` |
| Pranav | Pipeline integration, FastAPI backend, interactive web frontend & final report | `recsys/platform.py`, `recsys/api.py`, `app.py`, `frontend/`, `docs/` |
| Rajkumar | Module 5 multi-agent GenAI, catalog generation & SVG/report tooling | `recsys/genai.py`, `data/generate_catalog.py`, `tools/build_report.py` |

## End-to-End Flow

1. **Natural-Language Parsing (Module 5):** `RecommenderAgent` extracts constraints and preferences from user chat messages via a hybrid LLM client (`gemini` / `openai` / `ollama` / `structured_fallback`).
2. **Campaign Planning (Module 2):** Memoized A* selects the next campaign step (`ask_preference`, `lower_cost_alternative`, `wait`, `familiar`, `merchant_promotion`, `introduce_category`, `compare`) and tracks observed effects.
3. **Strategy Selection (Module 4):** Tabular `QPolicy` chooses among `popular`, `personalized`, `diverse`, `fair`, and `explore`.
4. **Graph & Soft CSP (Module 1):** Cached BFS builds explanation paths; branch-and-bound CSP solves the constrained slate over a representative-preserving 12-item pool.
5. **Bayesian Beliefs (Module 3):** Discounted `BetaBelief` estimates update from clicks, likes, purchases, gifts, attentive/inattentive ignores, verified reviews, and corroborated claim accuracy.
6. **Multi-Agent Coordination & Frontend (Module 5 + FastAPI):** `PlatformCoordinatorAgent`, `UserAgentPersona`, `MerchantAgent`, and `FairnessAgent` surface grounded explanations, merchant actions, and fairness audits directly in the web UI.
