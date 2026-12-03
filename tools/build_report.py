"""Generate standalone SVG charts, updated FINAL_REPORT.md, and optional FINAL_REPORT.pdf.

Uses only Python's standard library for SVG charts and Markdown report authoring.
If PyMuPDF (`pymupdf`) is installed, also exports `docs/FINAL_REPORT.pdf` cleanly.
"""
from html import escape
import json
from pathlib import Path
import statistics

ROOT = Path(__file__).resolve().parent.parent
RESULTS = ROOT / "results"
DOCS = ROOT / "docs"
CHARTS = RESULTS / "charts"

VARIANTS = ["popular", "personalized", "fixed_diversity", "learned", "no_planning", "no_belief_updates"]
LABELS = {
    "popular": "Popular",
    "personalized": "Purchase",
    "fixed_diversity": "Diversity",
    "learned": "Learned",
    "no_planning": "No Plan",
    "no_belief_updates": "No Updates",
}


def build_reward_svg(aggregate: dict) -> str:
    w, h, pad_l, pad_r, pad_t, pad_b = 640, 280, 56, 24, 44, 48
    plot_w = w - pad_l - pad_r
    plot_h = h - pad_t - pad_b
    max_y = 1.0
    bw = plot_w / len(VARIANTS)

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" style="font-family:Arial,sans-serif;background:#ffffff">',
        '<text x="56" y="24" font-size="14" font-weight="bold" fill="#132A40">Mean Reward per Decision (12 Held-Out Seeds, approx. 95% CI)</text>',
        f'<line x1="{pad_l}" y1="{pad_t}" x2="{pad_l}" y2="{h - pad_b}" stroke="#94A3B8" stroke-width="1"/>',
        f'<line x1="{pad_l}" y1="{h - pad_b}" x2="{w - pad_r}" y2="{h - pad_b}" stroke="#94A3B8" stroke-width="1"/>',
    ]
    for tick in (0.0, 0.2, 0.4, 0.6, 0.8, 1.0):
        y = h - pad_b - tick * plot_h
        parts.append(f'<line x1="{pad_l}" y1="{y:.1f}" x2="{w - pad_r}" y2="{y:.1f}" stroke="#E2E8F0" stroke-width="1"/>')
        parts.append(f'<text x="{pad_l - 8}" y="{y + 4:.1f}" font-size="10" text-anchor="end" fill="#475569">{tick:.1f}</text>')

    for idx, name in enumerate(VARIANTS):
        stat = aggregate[name]["reward_per_decision"]
        mean = stat["mean"]
        lo, hi = stat["approx_95_ci"]
        bar_h = max(0.0, min(max_y, mean)) * plot_h
        x = pad_l + idx * bw + 14
        bar_w = bw - 28
        y = h - pad_b - bar_h
        fill = "#0D9488" if name == "learned" else "#2563EB"
        cx = x + bar_w / 2
        y_lo = h - pad_b - max(0.0, min(max_y, lo)) * plot_h
        y_hi = h - pad_b - max(0.0, min(max_y, hi)) * plot_h
        parts.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{bar_w:.1f}" height="{bar_h:.1f}" rx="4" fill="{fill}"/>')
        parts.append(f'<line x1="{cx:.1f}" y1="{y_lo:.1f}" x2="{cx:.1f}" y2="{y_hi:.1f}" stroke="#132A40" stroke-width="1.5"/>')
        parts.append(f'<line x1="{cx - 5:.1f}" y1="{y_lo:.1f}" x2="{cx + 5:.1f}" y2="{y_lo:.1f}" stroke="#132A40" stroke-width="1.5"/>')
        parts.append(f'<line x1="{cx - 5:.1f}" y1="{y_hi:.1f}" x2="{cx + 5:.1f}" y2="{y_hi:.1f}" stroke="#132A40" stroke-width="1.5"/>')
        parts.append(f'<text x="{cx:.1f}" y="{y_hi - 6:.1f}" font-size="10" text-anchor="middle" fill="#132A40">{mean:.3f}</text>')
        parts.append(f'<text x="{cx:.1f}" y="{h - pad_b + 16}" font-size="10" text-anchor="middle" fill="#334155">{escape(LABELS[name])}</text>')

    parts.append("</svg>")
    return "\n".join(parts)


def build_trajectory_svg(curves: list[dict], rounds: int) -> str:
    w, h, pad_l, pad_r, pad_t, pad_b = 640, 280, 56, 24, 44, 52
    plot_w = w - pad_l - pad_r
    plot_h = h - pad_t - pad_b
    selected = [("popular", "#64748B"), ("personalized", "#D97706"), ("fixed_diversity", "#6366F1"), ("learned", "#0D9488")]

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" style="font-family:Arial,sans-serif;background:#ffffff">',
        f'<text x="56" y="24" font-size="14" font-weight="bold" fill="#132A40">Observed Mean Satisfaction Across {rounds} Rounds</text>',
        f'<line x1="{pad_l}" y1="{pad_t}" x2="{pad_l}" y2="{h - pad_b}" stroke="#94A3B8" stroke-width="1"/>',
        f'<line x1="{pad_l}" y1="{h - pad_b}" x2="{w - pad_r}" y2="{h - pad_b}" stroke="#94A3B8" stroke-width="1"/>',
    ]
    for tick in (0.2, 0.4, 0.6, 0.8):
        norm = (tick - 0.2) / 0.6
        y = h - pad_b - norm * plot_h
        parts.append(f'<line x1="{pad_l}" y1="{y:.1f}" x2="{w - pad_r}" y2="{y:.1f}" stroke="#E2E8F0" stroke-width="1"/>')
        parts.append(f'<text x="{pad_l - 8}" y="{y + 4:.1f}" font-size="10" text-anchor="end" fill="#475569">{tick:.1f}</text>')

    for idx, (name, color) in enumerate(selected):
        coords = []
        for r in range(rounds):
            vals = [p["satisfaction"] for p in curves if p["policy"] == name and p["round"] == r]
            sat = statistics.mean(vals) if vals else 0.5
            x = pad_l + (r / max(1, rounds - 1)) * plot_w
            y = h - pad_b - max(0.0, min(1.0, (sat - 0.2) / 0.6)) * plot_h
            coords.append(f"{'M' if r == 0 else 'L'}{x:.1f},{y:.1f}")
        parts.append(f'<path d="{" ".join(coords)}" fill="none" stroke="{color}" stroke-width="2.2"/>')
        lx = pad_l + idx * 145
        parts.append(f'<line x1="{lx}" y1="{h - 18}" x2="{lx + 18}" y2="{h - 18}" stroke="{color}" stroke-width="2.5"/>')
        parts.append(f'<text x="{lx + 24}" y="{h - 14}" font-size="10" fill="#1E293B">{escape(LABELS[name])}</text>')

    parts.append("</svg>")
    return "\n".join(parts)


def build_report() -> None:
    CHARTS.mkdir(parents=True, exist_ok=True)
    DOCS.mkdir(parents=True, exist_ok=True)

    evaluation = json.loads((RESULTS / "evaluation.json").read_text())
    policy = json.loads((RESULTS / "policy.json").read_text())
    curves = json.loads((RESULTS / "round_metrics.json").read_text())
    agg = evaluation["aggregate"]
    paired = evaluation["paired_differences"]
    rounds = evaluation["settings"]["rounds"]

    (CHARTS / "reward_comparison.svg").write_text(build_reward_svg(agg), encoding="utf-8")
    (CHARTS / "satisfaction_trajectory.svg").write_text(build_trajectory_svg(curves, rounds), encoding="utf-8")

    def mean(variant: str, metric: str) -> float:
        return agg[variant][metric]["mean"]

    table_rows = "\n".join(
        f"| {name} | {mean(name, 'reward_per_decision'):.4f} | {mean(name, 'click_rate'):.4f} | "
        f"{mean(name, 'purchase_rate'):.4f} | {mean(name, 'satisfaction'):.4f} | {mean(name, 'retention'):.4f} | "
        f"{mean(name, 'slate_diversity'):.4f} | {mean(name, 'merchant_jain'):.4f} | {mean(name, 'item_hhi'):.4f} | "
        f"{mean(name, 'replans'):.1f} | {mean(name, 'hard_violations'):.0f} |"
        for name in VARIANTS
    )

    fixed_diff = paired["fixed_diversity"]["reward_per_decision"]
    no_plan_sat = paired["no_planning"]["satisfaction"]

    md = f"""# Dynamic Recommendation Platform with User & Merchant Agents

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

## 2. Training & Evaluation Results (12 Held-Out Seeds × {rounds} Rounds)

- **Trained Policy (`results/policy.json`):** {len(policy['q'])} learned state bins across {policy['metadata']['training_decisions']:,} Q-learning updates (training seeds 500000–500199; evaluation seeds 100–111).
- **Hard-Constraint Integrity:** 0 violations across all 72 evaluated runs.

| Variant | Reward/Turn | Click Rate | Buy Rate | Satisfaction | Retention | Slate Diversity | Merchant Jain | Item HHI | Replans | Violations |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
{table_rows}

![Reward Comparison](../results/charts/reward_comparison.svg)

![Satisfaction Trajectory](../results/charts/satisfaction_trajectory.svg)

### Key Measured Takeaways
- **Learned vs. Fixed Baselines:** `learned` achieves {mean('learned', 'reward_per_decision'):.4f} reward/turn vs. {mean('popular', 'reward_per_decision'):.4f} (`popular`) and {mean('personalized', 'reward_per_decision'):.4f} (`personalized`), with {mean('learned', 'merchant_jain'):.4f} merchant exposure equality (Jain) and {mean('learned', 'retention'):.4f} user retention. Paired difference vs. `fixed_diversity` is {fixed_diff['mean']:.4f} (approx. 95% CI [{fixed_diff['approx_95_ci'][0]:.4f}, {fixed_diff['approx_95_ci'][1]:.4f}]).
- **Planning Trade-off:** `no_planning` achieves {mean('no_planning', 'reward_per_decision'):.4f} reward/turn (`satisfaction` paired delta [{no_plan_sat['approx_95_ci'][0]:.4f}, {no_plan_sat['approx_95_ci'][1]:.4f}]) because clarification (`ask_preference`) and `wait` turns carry negative immediate rewards, whereas planning improves merchant coverage (`merchant_jain` {mean('learned', 'merchant_jain'):.4f} vs. {mean('no_planning', 'merchant_jain'):.4f}) and handles budget/interest/rejection replans dynamically.
- **Belief Adaptation:** Disabling Bayesian belief updates (`no_belief_updates`) lowers click rate ({mean('no_belief_updates', 'click_rate'):.4f} vs. {mean('learned', 'click_rate'):.4f}), satisfaction ({mean('no_belief_updates', 'satisfaction'):.4f} vs. {mean('learned', 'satisfaction'):.4f}), and reward/turn ({mean('no_belief_updates', 'reward_per_decision'):.4f}).

## 3. Limitations & References
- Synthetic catalog (6 users, 5+1 merchants, 40+4 items) and simulated response rules; not validated on real user logs.
- Jin et al. (2025), *Beyond Static Testbeds: An Interaction-Centric Agent Simulation Platform for Dynamic Recommender Systems*, EMNLP.
- Wang et al. (2025), *Tunable LLM-based Proactive Recommendation Agent*, ACL.
- Zhang et al. (2025), *Leveraging Unpaired Feedback for Long-Term LLM-based Recommendation Tuning*, EMNLP Findings.
"""
    (DOCS / "FINAL_REPORT.md").write_text(md, encoding="utf-8")

    # Optionally export clean PDF when PyMuPDF is installed.
    try:
        import pymupdf

        html_body = (
            f"<h1>Dynamic Recommendation Platform with User &amp; Merchant Agents</h1>"
            f"<p><b>Artificial Intelligence — Group 13 | Modules 1–5 Complete</b></p>"
            f"<p>Trained Q-states: {len(policy['q'])} ({policy['metadata']['training_decisions']:,} updates) | "
            f"Hard constraint violations across 72 evaluation runs: 0</p>"
            f"<h2>Held-Out Evaluation Summary (12 Seeds, {rounds} Rounds)</h2>"
            f"<table border='1' cellspacing='0' cellpadding='4'>"
            f"<tr><th>Variant</th><th>Reward/Turn</th><th>Click</th><th>Buy</th><th>Sat</th><th>Ret</th><th>Div</th><th>Jain</th><th>Replans</th></tr>"
            + "".join(
                f"<tr><td>{name}</td><td>{mean(name, 'reward_per_decision'):.4f}</td>"
                f"<td>{mean(name, 'click_rate'):.4f}</td><td>{mean(name, 'purchase_rate'):.4f}</td>"
                f"<td>{mean(name, 'satisfaction'):.4f}</td><td>{mean(name, 'retention'):.4f}</td>"
                f"<td>{mean(name, 'slate_diversity'):.4f}</td><td>{mean(name, 'merchant_jain'):.4f}</td>"
                f"<td>{mean(name, 'replans'):.1f}</td></tr>"
                for name in VARIANTS
            )
            + "</table>"
            f"<h2>Architecture Summary</h2>"
            f"<ul>"
            f"<li><b>Module 1 (Search &amp; CSP):</b> Cached typed BFS graph + representative-preserving branch-and-bound soft CSP.</li>"
            f"<li><b>Module 2 (Planning):</b> Memoized A* over 7 campaign facts with cooldowns, steady-state completion, and replanning.</li>"
            f"<li><b>Module 3 (Uncertainty):</b> Discounted Beta preferences, purchase propensity, fulfillment reliability, and corroborated claim quality.</li>"
            f"<li><b>Module 4 (RL):</b> Tabular Q-learning across 5 ranking strategies with 12-seed frozen held-out evaluation.</li>"
            f"<li><b>Module 5 (GenAI &amp; Web UI):</b> Hybrid LLM adapter (Gemini/OpenAI/Ollama/Fallback) + 5 coordinated agents served by FastAPI.</li>"
            f"</ul>"
        )
        story = pymupdf.Story(html=html_body)
        writer = pymupdf.DocumentWriter(str(DOCS / "FINAL_REPORT.pdf"))
        mediabox = pymupdf.paper_rect("a4")
        where = mediabox + (36, 36, -36, -36)
        more = True
        while more:
            dev = writer.begin_page(mediabox)
            more, _ = story.place(where)
            story.draw(dev, None)
            writer.end_page()
        writer.close()
        print("Built SVG charts, docs/FINAL_REPORT.md, and docs/FINAL_REPORT.pdf.")
    except ImportError:
        print("Built SVG charts and docs/FINAL_REPORT.md (PyMuPDF not installed; skipped PDF).")


if __name__ == "__main__":
    build_report()
