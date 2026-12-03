# Requirements and Evidence Traceability

All five mandatory modules from `AI project Guidelines.pdf` and `Group 13 - Recommendation.pdf` are implemented and integrated behind an interactive FastAPI web interface.

| Requirement | Implementation & Verification Evidence |
|---|---|
| Users, items, merchants, categories, reviews, interactions | `recsys/models.py`; typed nodes and interaction edges in `recsys/search.py` |
| Relevant & alternative products, recommendation paths | Cached `RecommendationGraph` BFS up to 4 edges; saved `paths` inspected in UI and API |
| Mandatory vs. soft platform objectives & infeasibility explanation | Hard filters (`budget`, `stock`, `region`, `allowed_categories`, `max_recent_repeats`, `total_budget`) + branch-and-bound soft coverage penalties in `solve_slate`; `rejected` counts and `explanations` |
| Multi-step campaigns with preconditions, effects & replanning | Memoized A* over 7 Boolean `Facts` (`ask_preference`, `lower_cost_alternative`, `wait`, `familiar`, `merchant_promotion`, `introduce_category`, `compare`) + `CampaignController` |
| Probabilistic preferences, purchase probability & reliability | Discounted `BetaBelief` models in `recsys/uncertainty.py`, accounting for fractional clicks, discounted gifts, attention-aware silence, verified reviews, and corroborated claim quality |
| Sequential RL policy vs. fixed baselines & long-term effects | Tabular `QPolicy` in `recsys/rl.py` compared against `popular`, `personalized`, `fixed_diversity`, `no_planning`, and `no_belief_updates` over 24 rounds across 12 held-out seeds |
| Multi-agent Generative AI & grounded NL interaction | `recsys/genai.py`: `RecommenderAgent`, `UserAgentPersona`, `MerchantAgent`, `FairnessAgent`, and `PlatformCoordinatorAgent` using hybrid LLM adapter (`gemini`/`openai`/`ollama`/`structured_fallback`); LLM never bypasses Modules 1–4 item selection |
| Interactive Frontend (replaces CLI) | `app.py`, `recsys/api.py`, and `frontend/` (`index.html`, `styles.css`, `app.js`) |
| Reproducibility & automated tests | `python -m unittest discover -s tests -v`, `python run_all.py`, `results/evaluation.json`, `results/summary.md` |
