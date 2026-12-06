# Dynamic Recommendation Platform with User and Merchant Agents

**Artificial Intelligence Course Project — Group 13**

An end-to-end interactive e-commerce marketplace and adaptive AI recommendation platform integrating **Sign-Aware Graph Search & Soft CSP**, **Preference-Aware A* Campaign Planning**, **Hierarchical Bayesian Uncertainty**, **Double Q-Learning with UCB Exploration**, **Shopper Authentication**, and a **Grounded Multi-Agent Generative AI Layer** served through a **FastAPI web application**.

No external API keys are required to run, test, or evaluate the project. Every component runs out of the box using a built-in zero-credential structured-agent fallback, and can optionally connect live to **Google Gemini**, **OpenAI-compatible APIs**, or **local Ollama** from the in-app **Settings** tab.

---

## 1. Quick Start (Web Application)

Requires **Python 3.10+**. Install dependencies and start the server:

```sh
pip install -r requirements.txt
python app.py
```

Open **http://127.0.0.1:8000** in your browser.

### Demo Accounts & Authentication
- **Seeded Shopper Accounts:** `aarav`, `diya`, `rohan`, `meera`, `kabir`, `ananya` (default password: `demo123`), each configured with an Indian delivery state, item budget, and category interest.
- **Create Account & Profile Management:** Register a new shopper account with Indian state selection (`29` states across India), inspect login details and interest posteriors on the **Profile** tab, and update passwords (`scrypt` salted hashing + `HttpOnly` HMAC-signed session cookies).

### Application Walkthrough by Tab
| Tab | What It Demonstrates |
|---|---|
| **Store** | Natural-language search, quick prompt chips, collapsible **Filters** sidebar (item budget, cart total, delivery state, primary interest, strategy override, allowed categories), 3-item **Recommended for you** slate, 40-product catalog with category/price/popularity filters, and clickable **Product Details** pages with delivery checks and customer reviews. |
| **Profile** | Authenticated shopper identity, login credentials (`username`, `account ID`, password update form), shopper state/budget/satisfaction summary, and live Bayesian category interest bars. |
| **Reasoning** | Glassbox trace of the latest recommendation: BFS graph retrieval paths, hard-filter rejection counts, soft-CSP trade-offs, A* campaign plan sequence, RL state key & chosen strategy, Bayesian purchase/reliability estimates, and multi-agent coordination logs. |
| **Simulation** | Interactive 24-round marketplace simulation featuring price changes, verified negative reviews, budget drops, newcomer merchant entry, interest shifts, stock outages/restocks, autonomous seller promotions, KPI cards, and round-by-round trajectory & exposure charts. |
| **Benchmarks** | Live policy retraining (`200` episodes) and 12-seed frozen held-out evaluation comparing `learned` against baselines (`popular`, `personalized`, `fixed_diversity`) and ablations (`no_planning`, `no_belief_updates`), plus live inventory & seller trust table. |
| **Settings** | Hybrid LLM provider configuration (`auto`, `gemini`, `openai`, `ollama`, `offline`) with connection testing, alongside the live **Seller Fairness & Coverage Audit**. |
| **Architecture** | Step-by-step usage guide and technical summary of all five AI components. |
| **Team** | Group 13 member directory mapping each member's component ownership and source files. |

---

## 2. Core AI Components

1. **Graph Search & Branch-and-Bound Soft CSP (`recsys/search.py`):**
   - Builds a sign-aware heterogeneous graph over users, categories, related categories, items, merchants, and positive interactions/reviews, retrieving shortest explanation paths via cached BFS.
   - Enforces mandatory hard constraints without silent relaxation (per-item budget, cart total budget, stock availability, Indian state delivery coverage, category allow-lists, and repetition caps) and solves up to 3-item slates via exact branch-and-bound over a representative-preserving candidate pool.
2. **A* Campaign Planning & Execution Monitoring (`recsys/planning.py`):**
   - Plans multi-step recommendation campaigns over seven Boolean state facts (`known`, `supported`, `introduced`, `compared`, `engaged`, `affordable`, `rested`) using memoized A* search, action cooldowns, and dynamic replanning on rejections, negative reviews, budget drops, fatigue, or new category interests.
3. **Bayesian Reasoning under Uncertainty (`recsys/uncertainty.py`):**
   - Maintains discounted `BetaBelief` posteriors with hierarchical `(user, item)` residuals for category/item preferences, calibrated purchase probabilities, merchant fulfillment reliability, reviewer credibility, and corroborated claim quality (distinguishing weak clicks, discounted gift purchases, unattended ignores, and verified reviews).
4. **Sequential Reinforcement Learning (`recsys/rl.py`):**
   - Encodes evolving user/catalog observations into compact symmetric state bins and trains a tabular Double Q-learning policy with UCB exploration and empirical cold-state priors over five ranking strategies (`popular`, `personalized`, `diverse`, `fair`, `explore`).
5. **Grounded Multi-Agent Generative AI (`recsys/genai.py`):**
   - Coordinates `RecommenderAgent`, `UserAgentPersona`, `MerchantAgent`, `FairnessAgent`, and `PlatformCoordinatorAgent`. Natural-language requests are translated into structured constraints, autonomous merchant recovery/visibility promotions respond to low reviews or low exposure, and explanations remain strictly grounded in candidate items selected by the deterministic pipeline.

---

## 3. Held-Out Evaluation Summary

Trained across **200 episodes** (seeds `500000`–`500199`, `109` learned state bins) and evaluated with frozen weights across **12 independent held-out seeds** (`100`–`111`, `24` dynamic rounds per seed; `0` hard-constraint violations across all `72` runs):

| Policy Variant | Reward / Turn | Click Rate | Purchase Rate | Satisfaction | Retention | Seller Fairness | Violations |
|---|---:|---:|---:|---:|---:|---:|---:|
| **learned (Full System)** | **0.7374** | **0.3510** | **0.1127** | **0.4636** | **1.0000** | **0.9895** | **0** |
| no_planning | 0.6881 | 0.3563 | 0.1066 | 0.4622 | 0.9861 | 0.9462 | 0 |
| no_belief_updates | 0.6749 | 0.3300 | 0.1032 | 0.4494 | 0.9861 | 0.9867 | 0 |
| fixed_diversity | 0.6311 | 0.3267 | 0.0956 | 0.4368 | 0.9722 | 0.9617 | 0 |
| personalized | 0.5625 | 0.3532 | 0.1059 | 0.4418 | 0.9583 | 0.8568 | 0 |
| popular | 0.3391 | 0.2848 | 0.0838 | 0.3646 | 0.7917 | 0.7888 | 0 |

![Mean Reward Comparison](results/charts/reward_comparison.svg)

![Satisfaction Trajectory](results/charts/satisfaction_trajectory.svg)

Full numerical confidence intervals and paired seed-level comparisons are documented in [`docs/FINAL_REPORT.md`](docs/FINAL_REPORT.md) and [`results/evaluation.json`](results/evaluation.json).

---

## 4. Individual Contributions (Group 13)

Project responsibilities, implementation modules, and verification deliverables are divided equally across all ten members of Group 13 (also viewable in [`docs/TEAM_GUIDE.md`](docs/TEAM_GUIDE.md) and the in-app **Team** tab):

| Member | Individual Contribution & Owned Components | Primary Files |
|---|---|---|
| **Sushanth** | Core domain data models (`Item`, `Merchant`, `User`, `Interaction`, `Catalog`), Indian state normalization, shopper authentication service (`scrypt` password hashing, password updates, and HMAC-signed session tokens) | `recsys/models.py`, `recsys/auth.py` |
| **Sai** | Sign-aware heterogeneous recommendation graph, cached BFS path retrieval, 40-product synthetic catalog generator, and dataset documentation | `recsys/search.py`, `data/generate_catalog.py`, `data/DATA_CARD.md` |
| **Hari** | Mandatory hard-constraint filtering (budget, stock, Indian state delivery, allow-lists, repetition caps), exact branch-and-bound soft-CSP slate optimizer, low-exposure seller pool preservation, and catalog fixture | `recsys/search.py`, `data/catalog.json` |
| **Hema Kiran** | Memoized A* campaign planner over symbolic facts, action cooldowns, dynamic execution replanning, marketplace CSS layout, collapsible Store Filters panel, Profile view styling, and brand icon | `recsys/planning.py`, `frontend/styles.css`, `frontend/logo.svg` |
| **Pranava Sai** | Discounted Beta belief posteriors, hierarchical item residuals, merchant fulfillment reliability, reviewer credibility, corroborated claim quality, and verified customer review API workflows | `recsys/uncertainty.py`, `recsys/genai.py`, `recsys/api.py` |
| **Kalyan Ram** | Symmetric RL state encoding, Double Q-learning with UCB exploration, five-strategy ranking policy (`popular`, `personalized`, `diverse`, `fair`, `explore`), temporal credit updates, and persisted policy weights | `recsys/rl.py`, `results/policy.json` |
| **Shubhan** | Multi-round dynamic marketplace simulation engine (price shifts, negative reviews, budget drops, newcomer sellers, outages/restocks) and interactive Simulation dashboard charts & activity logs | `recsys/simulation.py`, `frontend/app.js` |
| **Raag** | Held-out 12-seed frozen evaluation harness, baseline & ablation paired comparisons, 37-test automated verification suite (unit, CSP, planning, beliefs, RL, GenAI, auth, FastAPI), and Benchmarks UI | `tests/test_modules.py`, `recsys/evaluation.py`, `results/evaluation.json` |
| **Pranav** | End-to-end decision pipeline integration, candidate deduplication, FastAPI REST endpoints & session cookie wiring, Storefront, Profile, and Product Details HTML/JS integration | `recsys/platform.py`, `recsys/api.py`, `app.py`, `frontend/index.html` |
| **Rajkumar** | Multi-agent GenAI layer (`RecommenderAgent`, `UserAgentPersona`, `MerchantAgent`, `FairnessAgent`, `PlatformCoordinatorAgent`), hybrid LLM client, Reasoning trace inspector, SVG chart generator, and technical report | `recsys/genai.py`, `tools/build_report.py`, `docs/FINAL_REPORT.md` |

---

## 5. Reproduce Tests, Training & Evaluation

Run the full 37-test automated verification suite:

```sh
python -m unittest discover -s tests -v
```

Rebuild the catalog, retrain the RL policy (`200` episodes), run the 12-seed held-out evaluation, and regenerate all SVG charts and [`docs/FINAL_REPORT.md`](docs/FINAL_REPORT.md):

```sh
python run_all.py
```

---

## 6. Repository Structure

| Path | Description |
|---|---|
| `app.py` | FastAPI Uvicorn server launcher (`http://127.0.0.1:8000`) |
| `run_all.py` | End-to-end reproduction script (tests, training, evaluation, report generation) |
| `requirements.txt` | Runtime dependencies (`fastapi`, `uvicorn`, `pydantic`, `httpx`) |
| `recsys/models.py` | Domain dataclasses and Indian state validation |
| `recsys/auth.py` | Shopper registration, `scrypt` password hashing, password updates & signed tokens |
| `recsys/search.py` | Sign-aware typed graph BFS and branch-and-bound soft-CSP slate solver |
| `recsys/planning.py` | Memoized A* campaign planner and dynamic execution monitor |
| `recsys/uncertainty.py` | Discounted Beta beliefs for preferences, purchase propensity, reliability & claims |
| `recsys/rl.py` | Double Q-learning policy, symmetric state encoder, and strategy selection |
| `recsys/genai.py` | Hybrid LLM client and five coordinated marketplace agents |
| `recsys/platform.py` | Unified recommendation pipeline connecting all five AI modules |
| `recsys/simulation.py` | Dynamic 24-round multi-agent simulator and RL training loop |
| `recsys/evaluation.py` | Frozen held-out evaluation across baselines and ablations |
| `recsys/api.py` | FastAPI REST API routes and static frontend serving |
| `frontend/` | Marketplace UI (`index.html`, `styles.css`, `app.js`, `logo.svg`) |
| `data/` | `catalog.json` (40 products), `generate_catalog.py`, and `DATA_CARD.md` |
| `results/` | `policy.json`, `evaluation.json`, `round_metrics.json`, and `charts/*.svg` |
| `docs/` | `FINAL_REPORT.md` and `TEAM_GUIDE.md` |
| `tools/build_report.py` | Pure-Python SVG chart builder and report generator |
| `tests/test_modules.py` | 37 automated unit, integration, authentication, and API tests |
