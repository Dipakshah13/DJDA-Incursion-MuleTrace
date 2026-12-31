# Stress Test Before Improvements (`stress_before.md`)

## 1. Adversarial Mule Scenarios & Honest Traps

| Scenario | Type | Target Count | Alerted | Rate (Recall or FAR) | Latency (ms) |
|---|---|---:|---:|---:|---:|
| Slow mules (4h–48h) | Mule Recall | 30 | 0 | 0.0000 | 2049.3 |
| Small amounts (₹1.5k–₹8.5k) | Mule Recall | 30 | 4 | 0.1333 | 483.8 |
| Split transfers (5 branches) | Mule Recall | 25 | 1 | 0.0400 | 473.7 |
| Long chains (6 hops) | Mule Recall | 30 | 4 | 0.1333 | 467.6 |
| Mules disguised as merchants | Mule Recall | 20 | 1 | 0.0500 | 475.4 |
| Payroll trap | Honest FAR | 10 | 0 | 0.0000 | 400.4 |
| Family shared devices (10x4) | Honest FAR | 40 | 0 | 0.0000 | 394.2 |
| Large one-off transfers | Honest FAR | 25 | 0 | 0.0000 | 425.2 |

## 2. Edge Cases & 20,000-Transaction Scale Test

- **Empty transactions**: PASS (alerts=0, scores=5)
- **Duplicate txn_id rejection**: PASS
- **Bad timestamp rejection**: PASS
- **20,000 transactions scale test**: PASS (6430.3 ms, alerts=0)
