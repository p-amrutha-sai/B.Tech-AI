# Ten-Person Team Guide and Module Walkthrough

This guide maps project components and deliverables equally across the ten-member Group 13 team and summarizes how the integrated platform operates.

## Responsibility Map

| Member | Responsibility | Main Files |
|---|---|---|
| Sushanth | Core domain records (Item, Merchant, User, Interaction, Catalog), Indian state validation, authentication service, password updates & signed sessions | `recsys/models.py`, `recsys/auth.py` |
| Sai | Sign-aware heterogeneous graph representation, cached BFS retrieval paths, 40-product catalog generator & data documentation | `recsys/search.py`, `data/generate_catalog.py`, `data/DATA_CARD.md` |
| Hari | Hard state-delivery/budget filters, branch-and-bound soft CSP slate optimization, low-exposure seller pool preservation & catalog fixture | `recsys/search.py`, `data/catalog.json` |
| Hema Kiran | Memoized A* campaign planning, cooldowns, replanning, plus marketplace styling, Store Filters panel, Profile card layout & custom logo | `recsys/planning.py`, `frontend/styles.css`, `frontend/logo.svg` |
| Pranava Sai | Discounted Beta evidence models, item residuals, fulfillment reliability, claim credibility & verified customer review workflows | `recsys/uncertainty.py`, `recsys/genai.py`, `recsys/api.py` |
| Kalyan Ram | Symmetric state encoding, Double Q-learning with UCB exploration, five-strategy action policy & frozen policy weights | `recsys/rl.py`, `results/policy.json` |
| Shubhan | Multi-round dynamic simulation engine (price shifts, promos, restocks, outages) & interactive Simulation dashboard charts/logs | `recsys/simulation.py`, `frontend/app.js` |
| Raag | Held-out 12-seed evaluation, baseline & ablation benchmarks, 37-test verification suite & Benchmarks UI | `tests/test_modules.py`, `recsys/evaluation.py`, `results/evaluation.json` |
| Pranav | Pipeline integration, candidate deduplication, FastAPI backend routes, Store, Profile & Product Details frontend wiring | `recsys/platform.py`, `recsys/api.py`, `app.py`, `frontend/index.html` |
| Rajkumar | Multi-agent GenAI coordinator (Recommender, User, Merchant, Fairness), Reasoning trace view, SVG chart tooling & final report | `recsys/genai.py`, `tools/build_report.py`, `docs/FINAL_REPORT.md` |

## End-to-End Flow

1. **Authentication & Account Isolation (`recsys/auth.py`):** Shoppers sign in, register with an Indian delivery state, or update passwords backed by salted `scrypt` hashes and `HttpOnly` HMAC-signed session cookies.
2. **Natural-Language Parsing & Coordination (`recsys/genai.py`):** `RecommenderAgent` extracts budget, state, category, and strategy constraints via a hybrid LLM client (`gemini` / `openai` / `ollama` / `structured_fallback`).
3. **Campaign Planning (`recsys/planning.py`):** Memoized A* selects the next campaign step (`ask_preference`, `lower_cost_alternative`, `wait`, `familiar`, `merchant_promotion`, `introduce_category`, `compare`) and monitors observed outcomes.
4. **Strategy Selection (`recsys/rl.py`):** Double `QPolicy` chooses among `popular`, `personalized`, `diverse`, `fair`, and `explore`.
5. **Graph Search & Soft CSP (`recsys/search.py`):** Cached BFS builds explanation paths; branch-and-bound CSP solves the constrained slate over a representative-preserving 12-item pool.
6. **Bayesian Beliefs (`recsys/uncertainty.py`):** Discounted `BetaBelief` estimates update from clicks, likes, purchases, gifts, attentive/inattentive ignores, verified reviews, and corroborated claim accuracy.
7. **Store, Profile, Reasoning & Audits (`recsys/api.py`, `frontend/`):** `PlatformCoordinatorAgent`, `MerchantAgent`, and `FairnessAgent` power the Store catalog and Filters panel, Product Details pages with reviews, Profile credentials/details view, Reasoning trace, Simulation arena, and Policy Benchmarks.
