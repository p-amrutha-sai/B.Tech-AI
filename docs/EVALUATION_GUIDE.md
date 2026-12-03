# Evaluation Walkthrough and Viva Guide

## Starting the Platform

1. Open a terminal in the repository root and run `python -m unittest discover -s tests -v`.
2. Start the web frontend with `python app.py` and open **http://127.0.0.1:8000**.
3. Optionally configure a live Gemini, OpenAI-compatible, or local Ollama provider under **GenAI & Fairness Audit** (or leave it in automatic `structured_fallback` mode—no private credentials are needed).

## Live Demonstration Flow (5–7 Minutes)

1. **Problem Overview:** Six synthetic user personas (`u0`–`u5`) interact over multi-round horizons while budgets, inventory, prices, interests, and merchant exposures evolve.
2. **Natural-Language Recommendation (Modules 1–5):**
   - In **Interactive Recommender**, select `u0` and send `"Recommend tech or books under 30"`.
   - Point out the `RecommenderAgent` parsed constraints, Q-learning strategy badge, A* campaign intent, BFS graph paths on each card, Beta purchase probabilities, and grounded item explanations.
3. **Hard-Constraint Infeasibility:**
   - Send `"Only books under 1"` (or set budget to `1`). Observe the empty slate (`status: infeasible`) with exact hard-constraint rejection counts—showing mandatory constraints are never relaxed.
4. **Interactive Feedback & Replanning:**
   - Click **Buy**, **Reject**, or **Bad Review** on a recommended item. Show how `BetaBelief` posteriors, user satisfaction, merchant stock/promo pricing, Fairness Agent status, and A* replanning update immediately.
5. **Multi-Agent Arena (24-Round Simulation):**
   - Open **Multi-Agent Arena**, set seed `42`, and click **Run Full Simulation** (or **Step 1 Round**).
   - Highlight dynamic events (round 4 price hike, round 6 negative review, round 8 budget drop, round 10 new merchant `m5`, round 12 interest shifts, round 16 stock outage, round 20 restock, and proactive merchant promotions), User/Merchant/Fairness logs, and the SVG trajectory curves.
6. **Baselines, Ablations & Trade-offs:**
   - Open **Catalog & Policy Lab** and inspect the 12-seed benchmark table and chart from `results/evaluation.json` / `results/summary.md`.
   - Explain why `learned` improves merchant Jain equality and retention over `popular`/`personalized` while acknowledging the immediate-reward trade-off of `ask_preference`/`wait` turns in `no_planning`.

## Key Viva Questions

- **How does Module 5 respect Modules 1–4?** `RecommenderAgent` parses natural language into constraints and generates explanations strictly from `decision["items"]`, `paths`, `predictions`, `slate`, and `plan`; the LLM never picks products directly.
- **Why does `select_pool` preserve representatives?** Within the 12-item pool cap, top-3 scored items plus one representative per category and per lowest-exposure merchant are reserved without silent truncation so new entrants like `m5` are not starved.
- **How is merchant trust protected?** Self-reported `claimed_quality` is shrunk toward `0.5` by independently corroborated claim credibility (`self.claims`), and a shared transaction key prevents double-counting fulfillment across a purchase and its review.
- **Why did `replans` decrease and how does the planner avoid thrashing?** Passive `"ignore"` interactions no longer trigger `"reject"` replans, `lower_cost_alternative` accepts non-rejected feasible slates, and unsuccessful `introduce_category`/`compare` steps enter a 2-turn `familiar` cooldown instead of clearing the plan every round.
