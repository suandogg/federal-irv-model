# Federal Phase 4c release runs

Each scenario uses 10,000 draws, parcel counting and seed 20261014. The elapsed times are wall-clock on the development host, with both four-worker runs sharing that host. The error shown is one Monte Carlo standard error.

| Scenario | Elapsed seconds | Labor majority | Coalition majority | One Nation majority | Hung parliament |
|---|---:|---:|---:|---:|---:|
| current | 1570.1 | 19.82% ± 0.40 pp | 1.73% ± 0.13 pp | 3.18% ± 0.18 pp | 75.20% ± 0.43 pp |
| on28 | 1570.8 | 10.71% ± 0.31 pp | 0.01% ± 0.01 pp | 3.35% ± 0.18 pp | 85.90% ± 0.35 pp |

- Current polling · [Seat distribution](release/current/summary.csv) · [Government arithmetic and changes vs Phase 4b](release/current/phase4b_comparison.csv) · [Closest 15 seats](release/current/closest.csv)
- ON 28 · [Seat distribution](release/on28/summary.csv) · [Government arithmetic and changes vs Phase 4b](release/on28/phase4b_comparison.csv) · [Closest 15 seats](release/on28/closest.csv)
- [80%, 90% and 95% seat intervals](release_seat_intervals.csv)
