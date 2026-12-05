# Ten-Person Team Guide and Module Walkthrough

This guide maps project modules and deliverables evenly across the ten-person team and summarizes how the integrated system works.

## Responsibility Map

| Member | Responsibility | Main Files |
|---|---|---|
| Sushanth | Core domain records (Item, Merchant, User, Interaction, Catalog), authentication service, password hashing & signed sessions | `recsys/models.py`, `recsys/auth.py` |
| Sai | Heterogeneous graph representation, cached BFS retrieval paths, synthetic catalog generator & data documentation | `recsys/search.py`, `data/generate_catalog.py`, `data/DATA_CARD.md` |
| Hari | Hard delivery/budget filters, branch-and-bound soft CSP slate optimization, pool preservation & synthetic catalog fixture | `recsys/search.py`, `data/catalog.json` |
| Hema Kiran | Memoized A* campaign planning, cooldowns, replanning, plus storefront styling, sticky collapsible profile panel & custom logo | `recsys/planning.py`, `frontend/styles.css`, `frontend/logo.svg` |
| Pranava Sai | Discounted Beta evidence models, fulfillment reliability, claim credibility & verified customer review workflows | `recsys/uncertainty.py`, `recsys/genai.py`, `recsys/api.py` |
| Kalyan Ram | Tabular Q-learning state encoding, five-strategy action policy, temporal credit updates & frozen policy weights | `recsys/rl.py`, `results/policy.json` |
| Shubhan | Multi-round dynamic simulation engine (price hikes, promos, restocks, outages) & interactive Simulation dashboard charts/logs | `recsys/simulation.py`, `frontend/app.js` |
| Raag | Held-out multi-seed evaluation, baseline & ablation benchmarks, full verification test suite & Benchmarks UI | `tests/test_modules.py`, `recsys/evaluation.py`, `results/evaluation.json` |
| Pranav | Pipeline integration, FastAPI backend routes (items, recommendations, auth cookies), Storefront & Product Details frontend wiring | `recsys/platform.py`, `recsys/api.py`, `app.py`, `frontend/index.html` |
| Rajkumar | Multi-agent GenAI coordinator (Recommender, User, Merchant, Fairness), AI Trace view, SVG chart tooling & final reports | `recsys/genai.py`, `tools/build_report.py`, `docs/FINAL_REPORT.md` |

## End-to-End Flow

1. **Authentication & Profile Isolation (`recsys/auth.py`):** Shoppers sign in or register accounts backed by salted `scrypt` password hashes and `HttpOnly` HMAC-signed session cookies.
2. **Natural-Language Parsing & Coordination (`recsys/genai.py`):** `RecommenderAgent` extracts constraints and preferences via a hybrid LLM client (`gemini` / `openai` / `ollama` / `structured_fallback`).
3. **Campaign Planning (`recsys/planning.py`):** Memoized A* selects the next campaign step (`ask_preference`, `lower_cost_alternative`, `wait`, `familiar`, `merchant_promotion`, `introduce_category`, `compare`) and tracks observed effects.
4. **Strategy Selection (`recsys/rl.py`):** Tabular `QPolicy` chooses among `popular`, `personalized`, `diverse`, `fair`, and `explore`.
5. **Graph Search & Soft CSP (`recsys/search.py`):** Cached BFS builds explanation paths; branch-and-bound CSP solves the constrained slate over a representative-preserving 12-item pool.
6. **Bayesian Beliefs (`recsys/uncertainty.py`):** Discounted `BetaBelief` estimates update from clicks, likes, purchases, gifts, attentive/inattentive ignores, verified reviews, and corroborated claim accuracy.
7. **Storefront, Product Details & Audits (`recsys/api.py`, `frontend/`):** `PlatformCoordinatorAgent`, `MerchantAgent`, and `FairnessAgent` power the Storefront catalog grid, Product Details pages with reviews, AI Trace inspection, Simulation arena, and Policy Benchmarks.
