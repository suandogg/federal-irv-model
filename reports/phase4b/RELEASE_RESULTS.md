# Federal 10,000-draw release runs

The ordered process pool used three count workers per scenario and a shared seed of 20261014. The two jobs ran concurrently. The elapsed host times can include contention and interruptions. Current polling uses the Phase 4 aggregate and a 16-month horizon. ON 28 uses the fixed stress inputs at an election-day horizon.

| Scenario | Elapsed seconds | Labor majority | Coalition majority | One Nation majority | Hung parliament |
|---|---:|---:|---:|---:|---:|
| current | 1831.7 | 17.44% ± 0.38 pp | 1.58% ± 0.12 pp | 2.76% ± 0.16 pp | 78.16% ± 0.41 pp |
| on28 | 1848.3 | 8.05% ± 0.27 pp | 0.01% ± 0.01 pp | 2.77% ± 0.16 pp | 89.14% ± 0.31 pp |

The ± numbers are one Monte Carlo standard error in percentage points. They measure variation from the finite draw count. Historical miscalibration, polling assumptions and candidate-field uncertainty are much larger sources of error.

- **Current polling** · [Seat distributions](release/current/summary.csv) · [Majority and support arithmetic](release/current/events.csv) · [Closest 15 seats](release/current/closest.csv)
- **ON 28** · [Seat distributions](release/on28/summary.csv) · [Majority and support arithmetic](release/on28/events.csv) · [Closest 15 seats](release/on28/closest.csv)
- [80%, 90% and 95% intervals by party](release_seat_intervals.csv)
