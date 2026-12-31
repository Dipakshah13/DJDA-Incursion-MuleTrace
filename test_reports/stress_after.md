# Final Holdout Evaluation (`stress_after.md`)

Unused seeds `201..211`, comparing **Old Model** (`artifacts_backup_v2`) vs **New Model** (`detection/artifacts`).

| Scenario | Metric | N | Old Alert (>=50) | New Alert (>=50) | New Review (30-49) | New Alert+Review | Latency (New ms) |
|---|---|---:|---:|---:|---:|---:|---:|
| Slow mules (6h-60h) | Mule Recall | 30 | 0/30 (0.0%) | 0/30 (0.0%) | 1/30 (3.3%) | 3.3% | 567.8 |
| Small amounts (1k-7.5k) | Mule Recall | 30 | 5/30 (16.7%) | 6/30 (20.0%) | 0/30 (0.0%) | 20.0% | 586.7 |
| Split-then-merge (6 branches) | Mule Recall | 32 | 5/32 (15.6%) | 6/32 (18.8%) | 3/32 (9.4%) | 28.1% | 529.9 |
| Long chains (7 hops) | Mule Recall | 35 | 5/35 (14.3%) | 4/35 (11.4%) | 1/35 (2.9%) | 14.3% | 529.9 |
| Mules disguised as merchants | Mule Recall | 20 | 5/20 (25.0%) | 6/20 (30.0%) | 0/20 (0.0%) | 30.0% | 614.3 |
| Missing devices (all None) | Mule Recall | 20 | 4/20 (20.0%) | 4/20 (20.0%) | 0/20 (0.0%) | 20.0% | 491.4 |
| Honest: Payroll | Honest FAR | 10 | 0/10 (0.0%) | 0/10 (0.0%) | 0/10 (0.0%) | 0.0% | 504.7 |
| Honest: Festival sales | Honest FAR | 15 | 0/15 (0.0%) | 0/15 (0.0%) | 0/15 (0.0%) | 0.0% | 478.4 |
| Honest: Rent collectors | Honest FAR | 10 | 0/10 (0.0%) | 0/10 (0.0%) | 0/10 (0.0%) | 0.0% | 490.6 |
| Honest: Family shared devices | Honest FAR | 40 | 0/40 (0.0%) | 1/40 (2.5%) | 0/40 (0.0%) | 2.5% | 502.7 |
| Honest: Large one-offs | Honest FAR | 25 | 0/25 (0.0%) | 0/25 (0.0%) | 0/25 (0.0%) | 0.0% | 485.0 |
