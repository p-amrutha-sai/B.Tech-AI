"""Reproduce tests, Q-policy training, held-out evaluation, and report/chart artifacts."""
from pathlib import Path
import subprocess
import sys
import unittest

from recsys.evaluation import evaluate
from recsys.simulation import train_policy

ROOT = Path(__file__).resolve().parent
RESULTS = ROOT / "results"


def main() -> None:
    print("1/4 Running unit & integration test suite...", flush=True)
    suite = unittest.defaultTestLoader.discover(str(ROOT / "tests"))
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    if not result.wasSuccessful():
        raise SystemExit(1)

    print("2/4 Training Q-learning policy (200 episodes x 24 rounds)...", flush=True)
    policy = train_policy(
        episodes=200,
        rounds=24,
        seed=7,
        progress=lambda ep, total: print(f"  Episode {ep}/{total}", flush=True),
    )
    policy_path = RESULTS / "policy.json"
    policy.save(policy_path)
    print(f"  Saved {len(policy.q)} states to {policy_path}", flush=True)

    print("3/4 Running frozen held-out evaluation (12 seeds x 6 variants)...", flush=True)
    eval_result = evaluate(
        policy_path,
        RESULTS,
        seeds=range(100, 112),
        rounds=24,
        progress=lambda name: print(f"  Evaluating {name}...", flush=True),
    )
    for name, metrics in eval_result["aggregate"].items():
        print(
            f"  {name:20} reward/turn={metrics['reward_per_decision']['mean']:.4f} "
            f"satisfaction={metrics['satisfaction']['mean']:.4f} "
            f"violations={metrics['hard_violations']['mean']:.0f}",
            flush=True,
        )

    print("4/4 Rebuilding report & SVG charts...", flush=True)
    subprocess.run([sys.executable, str(ROOT / "tools" / "build_report.py")], cwd=ROOT, check=True)
    print("Reproduction complete. Launch the web UI with: python app.py", flush=True)


if __name__ == "__main__":
    main()
