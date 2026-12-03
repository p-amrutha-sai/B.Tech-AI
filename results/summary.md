# Measured synthetic evaluation

| Policy | reward_per_decision | click_rate | purchase_rate | satisfaction | retention | slate_diversity | merchant_jain | item_hhi | purchase_brier |
|---|---|---|---|---|---|---|---|---|---|
| popular | 0.3375 | 0.2820 | 0.0903 | 0.3659 | 0.7917 | 0.7690 | 0.1979 | 0.1434 | 0.0875 |
| personalized | 0.4941 | 0.3401 | 0.1164 | 0.4822 | 0.9861 | 0.5283 | 0.5294 | 0.0613 | 0.1154 |
| fixed_diversity | 0.6391 | 0.3470 | 0.1065 | 0.4437 | 1.0000 | 0.6628 | 0.7882 | 0.0460 | 0.1056 |
| learned | 0.6611 | 0.3688 | 0.1116 | 0.4827 | 0.9722 | 0.6085 | 0.8851 | 0.0422 | 0.1107 |
| no_planning | 0.7706 | 0.3985 | 0.1203 | 0.5020 | 0.9722 | 0.5566 | 0.7269 | 0.0372 | 0.1171 |
| no_belief_updates | 0.5714 | 0.3282 | 0.1019 | 0.3919 | 0.9444 | 0.6750 | 0.8584 | 0.0500 | 0.1028 |

See evaluation.json for seed-level values, approximate intervals and paired differences. All policies share the same hard constraints and symbolic planner except the explicit no_planning ablation.
