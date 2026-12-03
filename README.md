# Dynamic Recommendation Platform with User and Merchant Agents

A 5-module interactive AI recommendation platform combining **Graph Search & Soft CSP**, **A* Campaign Planning**, **Discounted Bayesian Uncertainty**, **Tabular Q-Learning**, and a **Multi-Agent Generative AI Layer** served through a **FastAPI web application**.

No private API keys are required to run or evaluate the platform. All five modules execute end-to-end out of the box with a zero-credential structured-agent fallback, and can connect live to **Google Gemini**, **OpenAI-compatible APIs**, or **local Ollama** via environment variables or the in-app **GenAI & Fairness Audit** settings tab.

## Quick Start (Web Frontend)

Requires **Python 3.10+**. Install runtime dependencies (if not already present) and start the web application:

```sh
pip install -r requirements.txt
python app.py
```

Then open **http://127.0.0.1:8000** in your browser. (`python -m recsys` also starts the same web server.)

### What You Can Do in the Web Interface
1. **Interactive Recommender (Modules 1–5):** Select or adjust any user persona (`u0`–`u5`, budget, cart total budget, region, declared category, mandatory allow-list), submit natural-language shopping requests, inspect BFS explanation paths, Beta preference beliefs, A* campaign steps, CSP rejections/trade-offs, grounded GenAI explanations, and submit real-time clicks, likes, purchases, gifts, rejections, or reviews.
2. **Multi-Agent Arena:** Step round-by-round or run full 24-round dynamic simulations (price hikes, negative reviews, budget drops, new merchant `m5`, interest shifts, stock outage, restock, and proactive merchant promos) while watching live SVG trajectories and User, Merchant, Fairness, and Coordinator agent logs.
3. **Catalog & Policy Lab:** Browse live catalog state (including merchant reliability vs. claimed quality and description versions), retrain the Q-learning policy, and run 12-seed frozen held-out evaluations against baselines and ablations.
4. **GenAI & Fairness Audit:** Configure or test live LLM providers (`auto`, `gemini`, `openai`, `ollama`, `offline`) and inspect live Fairness Agent audits (merchant Jain index, category entropy, and user-group coverage).

## Reproduce Tests, Training & Evaluation

```sh
python -m unittest discover -s tests -v
python run_all.py
```

`run_all.py` runs the unit/integration/API test suite, trains `results/policy.json` across 200 synthetic episodes (seeds `500000`–`500199`), runs frozen held-out evaluations across 12 independent seeds (`100`–`111`) for all six policy variants, and rebuilds `results/charts/*.svg`, `docs/FINAL_REPORT.md`, and `docs/FINAL_REPORT.pdf`.

## Repository Map

| Path | Purpose |
|---|---|
| `app.py`, `recsys/api.py`, `recsys/__main__.py` | FastAPI backend and web server entrypoint |
| `frontend/` | Interactive single-page web UI (`index.html`, `styles.css`, `app.js`) |
| `recsys/models.py` | Core dataclasses (`Item`, `Merchant`, `User`, `Interaction`, `Catalog`) |
| `recsys/search.py` | Module 1: Cached typed graph BFS + representative-preserving branch-and-bound soft CSP |
| `recsys/planning.py` | Module 2: Memoized A* campaign planner with cooldowns and execution monitoring |
| `recsys/uncertainty.py` | Module 3: Discounted Beta beliefs for preferences, purchase propensity, reliability & claim quality |
| `recsys/rl.py` | Module 4: Tabular Q-learning state encoding, 5 ranking strategies, persistence |
| `recsys/genai.py` | Module 5: Hybrid LLM adapter + `RecommenderAgent`, `UserAgentPersona`, `MerchantAgent`, `FairnessAgent`, `PlatformCoordinatorAgent` |
| `recsys/platform.py` | End-to-end pipeline integration |
| `recsys/simulation.py` | Multi-round dynamic user/merchant simulation engine and Q-policy training |
| `recsys/evaluation.py` | Frozen held-out evaluation across baselines and ablations |
| `data/` | Synthetic catalog fixture (`catalog.json`), generator (`generate_catalog.py`), and `DATA_CARD.md` |
| `tests/test_modules.py` | Unit, integration, GenAI, and FastAPI endpoint tests |
| `results/` | Trained `policy.json`, `evaluation.json`, `metrics.csv`, `round_metrics.json`, `summary.md`, and SVG charts |
| `tools/build_report.py` | Pure-Python SVG chart generator and report compiler |
| `docs/` | `FINAL_REPORT.md`/`.pdf`, `REQUIREMENTS.md`, `EVALUATION_GUIDE.md`, `TEAM_GUIDE.md`, `ACKNOWLEDGMENTS.md` |
