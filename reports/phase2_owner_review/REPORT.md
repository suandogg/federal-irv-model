# Phase 2 owner review

The OTH projection starts at each seat's observed 2025 share and applies the existing 0.7 strength only to the change from the turnout-weighted 2025 national OTH share. The 2025 replay explicitly uses the historical candidate field. All 150 winning parties match and all seat primaries are within 0.5 points. The largest error across all seats and parties is 0.0321 pp. The expected-fail marker was removed.

| Seat | Observed and replay winner | Largest absolute primary error |
|---|---|---:|
| Bean | ALP | 0.0269 pp |
| Goldstein | LNP | 0.0307 pp |
| Kennedy | OTH | 0.0170 pp |
| Mayo | OTH | 0.0026 pp |

For a selected new dual contest, the default National fraction is 44.00% in NSW, 5.79% in SA, 73.94% in Victoria, 27.26% in WA, or 27.80% nationally where no state value exists. State and national statistics weight the historical contests equally. A roster fraction takes precedence. A blank second-party field infers the other party when the historical Coalition candidate was Liberal or National. The trace records the source used.

Barker, Grey and Bendigo are possible. For Barker and Grey the prefill uses Task G's 17.86% open-seat conditional rate because its unconditional incumbent-held estimate is zero. Bendigo uses Task G's 3.91% estimate. The four WA repeats are confirmed. Farrer remains possible with its roster-supplied split.

## Scenario attribution

Both scenarios use 200 draws with seed 20261014 at each commit. Central changes are relative to the immediately preceding step.

| Change | Default central winners | ON 28 central winners |
|---|---|---|
| OTH anchor | Bean IND → ALP. Bradfield and Goldstein IND → LNP. | Deakin LNP → ALP. |
| Split fallback | 0 | 0 |
| Historical pair status | Bendigo ALP → LNP. | Grey ON → LNP. |
| Combined versus e827961 | 4 | 2 |

Party vectors are ALP, LNP, GRN, ON, IND, OTH. The final central totals are 93, 45, 1, 0, 9, 2 at default and 61, 25, 3, 56, 4, 1 at ON 28. The corresponding simulation means are 92.235, 42.690, 1.180, 0.110, 11.785, 2.000 and 62.265, 26.025, 2.980, 52.210, 5.100, 1.420. `simulation_by_item.csv` gives each step's mean seat change by party. `on28_top_15.csv` lists the highest central One Nation shares.

The fallback alone activates no new central contest and gives 82 new divisions at least one activation in both simulated scenarios. After historical pairs enter the roster draw, 83 new divisions use a default split at least once. Final activation counts are in `results/3/default_activations.csv` and `results/3/on28_activations.csv`. The four WA repeats are the only central dual contests. In both final simulations Barker activates 32 times, Grey 39, Bendigo 5, Farrer 16 with its supplied split, and New England 20 with the default NSW split.
