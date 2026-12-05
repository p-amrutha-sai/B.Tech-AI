# Measured synthetic evaluation

| Policy | reward_per_decision | click_rate | purchase_rate | satisfaction | retention | slate_diversity | merchant_jain | item_hhi | purchase_brier |
|---|---|---|---|---|---|---|---|---|---|
| popular | 0.3375 | 0.2820 | 0.0903 | 0.3659 | 0.7917 | 0.7690 | 0.1979 | 0.1434 | 0.0875 |
| personalized | 0.4941 | 0.3401 | 0.1164 | 0.4822 | 0.9861 | 0.5283 | 0.5294 | 0.0613 | 0.1154 |
| fixed_diversity | 0.6391 | 0.3470 | 0.1065 | 0.4437 | 1.0000 | 0.6628 | 0.7882 | 0.0460 | 0.1056 |
| learned | 0.6550 | 0.3724 | 0.1147 | 0.4948 | 0.9722 | 0.5830 | 0.8762 | 0.0441 | 0.1116 |
| no_planning | 0.7785 | 0.4029 | 0.1225 | 0.5125 | 0.9722 | 0.5342 | 0.7901 | 0.0360 | 0.1194 |
| no_belief_updates | 0.5460 | 0.3324 | 0.0979 | 0.3974 | 0.9167 | 0.6054 | 0.9469 | 0.0578 | 0.1009 |

See evaluation.json for seed-level values, approximate intervals and paired differences. All policies share the same hard constraints and symbolic planner except the explicit no_planning ablation.
