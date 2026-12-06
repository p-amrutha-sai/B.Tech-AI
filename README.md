# Dynamic Recommendation Platform with User and Merchant Agents

An interactive AI e-commerce marketplace and recommendation platform combining **Graph Search & Soft CSP**, **A* Campaign Planning**, **Discounted Bayesian Uncertainty**, **Sequential Q-Learning**, **Shopper Authentication**, and a **Multi-Agent Generative AI Layer** served through a **FastAPI web application**.

No private API keys are required to run or evaluate the platform. All modules execute end-to-end out of the box with a zero-credential structured-agent fallback, and can connect live to **Google Gemini**, **OpenAI-compatible APIs**, or **local Ollama** via environment variables or the in-app **Settings** tab.

## Quick Start (Web Storefront)

Requires **Python 3.10+**. Install runtime dependencies and start the web application:

```sh
pip install -r requirements.txt
python app.py
```

Then open **http://127.0.0.1:8000** in your browser.

### Key Features
1. **Storefront & Product Details:** Browse 40 distinct catalog products with verified photography by category, search, or sort; open full product detail pages with Indian state delivery eligibility, seller reliability, related items, and verified customer reviews.
2. **Authentication & Personalization:** Register a new shopper account (with Indian state selection, budget, and category interest) or sign in (seeded demo password: `demo123` for `aarav`, `diya`, `rohan`, `meera`, `kabir`, `ananya`) with salted `scrypt` password hashing and `HttpOnly` HMAC-signed session cookies.
3. **AI Trace & Multi-Agent Simulation:** Inspect graph paths, campaign steps, Bayesian preference/trust posteriors, soft-CSP trade-offs, and agent coordination logs in **AI Trace**, or run 24-round dynamic marketplace simulations in **Simulation**.
4. **Policy Benchmarks:** Retrain the RL policy and evaluate across 12 held-out seeds against baselines and ablations in **Benchmarks**.

## Reproduce Tests, Training & Evaluation

```sh
python -m unittest discover -s tests -v
python run_all.py
```

`run_all.py` runs the automated test suite, trains `results/policy.json` across 200 synthetic episodes (seeds `500000`–`500199`), runs frozen held-out evaluations across 12 independent seeds (`100`–`111`), and rebuilds `results/charts/*.svg` and `docs/FINAL_REPORT.md`.

## Repository Map

| Path | Purpose |
|---|---|
| `app.py`, `recsys/api.py` | FastAPI backend and web server entrypoint |
| `recsys/auth.py` | Shopper authentication service (`scrypt` hashing & signed sessions) |
| `frontend/` | Storefront single-page web UI (`index.html`, `styles.css`, `app.js`, `logo.svg`) |
| `recsys/models.py` | Core dataclasses (`Item`, `Merchant`, `User`, `Interaction`, `Catalog`) |
| `recsys/search.py` | Sign-aware typed graph BFS + representative-preserving branch-and-bound soft CSP |
| `recsys/planning.py` | Memoized A* campaign planner with cooldowns and execution monitoring |
| `recsys/uncertainty.py` | Discounted Beta beliefs for preferences, purchase propensity, reliability & claim quality |
| `recsys/rl.py` | Sequential Q-learning state encoding, ranking strategies, and policy persistence |
| `recsys/genai.py` | Hybrid LLM adapter + `RecommenderAgent`, `UserAgentPersona`, `MerchantAgent`, `FairnessAgent`, `PlatformCoordinatorAgent` |
| `recsys/platform.py` | End-to-end pipeline integration |
| `recsys/simulation.py` | Multi-round dynamic user/merchant simulation engine and policy training |
| `recsys/evaluation.py` | Frozen held-out evaluation across baselines and ablations |
| `data/` | Synthetic catalog fixture (`catalog.json`), generator (`generate_catalog.py`), and `DATA_CARD.md` |
| `tests/test_modules.py` | Unit, integration, GenAI, authentication, and FastAPI endpoint tests |
| `results/` | Trained `policy.json`, `evaluation.json`, `round_metrics.json`, and SVG charts |
| `tools/build_report.py` | Pure-Python SVG chart generator and report compiler |
| `docs/` | `FINAL_REPORT.md` and `TEAM_GUIDE.md` |
