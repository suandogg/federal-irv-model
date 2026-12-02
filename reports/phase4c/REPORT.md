# Federal widening comparison

## Design and decision

Each comparison uses the Phase 4b historical candidate fields, the identical 200-draw seed and historical preference, national-tail and Independent-wave settings. The common multiplier scales exactly the state and seat-class shocks. It does not scale the national polling error, Independent wave or seat-level residual. The independent multiplier changes only the remaining seat residual.

The correlated-only grid was 1.0, 1.5, 2.0 and 2.5. The joint grid combined independent multipliers 1.25, 1.5 and 2.0 with correlated multipliers 1.5, 2.0 and 2.5. For each held-out year, fit on the other election by minimising candidate-winner Brier, breaking ties with the mean winner log score. The log score uses Jeffreys smoothing, `(hits + 0.5)/(200 + candidate count / 2)`, for finite-draw zero counts. Greater log score and smaller Brier are better. A candidate had to improve both average scores and preserve both close-seat coverage levels in both elections. A is the fixed Phase 4b release benchmark rather than a new refit.

| Variant | 2022 close 80% / 95% | 2025 close 80% / 95% | Mean held-out Brier | Mean held-out log score |
|---|---:|---:|---:|---:|
| A · independent 2, correlated 1 | 85% / 85% | 64% / 93% | .2248 | −.4477 |
| B · correlated only | 69% / 85% | 36% / 86% | .2139 | −.4362 |
| C · split | 77% / 85% | 50% / 86% | .2143 | −.4357 |
| Adopted fallback · independent 1.5, correlated 1 | 77% / 92% | 43% / 79% | .2166 | −.4344 |

B and C both improve the average winner scores, but neither preserves A’s close-seat coverage. With no eligible alternative, the release adopts the owner’s 1.5× independent fallback. The adopted fallback also gives up some close-seat coverage versus A in exchange for better probability scores and less primary overcoverage. The trade-off is particularly pronounced in 2025. The 2022 test in B selected correlated 1.0, the lower grid edge. C picked independent 1.25 and correlated 1.5 in both folds, both lower edges of the joint grid. Neither fold selected the upper correlated edge.

| Variant | 2022 overall margins 80% / 95% | 2025 overall margins 80% / 95% | 2022 primary 80% / 95% | 2025 primary 80% / 95% |
|---|---:|---:|---:|---:|
| A | 85% / 93% | 79% / 95% | 90% / 96% | 91% / 98% |
| B | 67% / 88% | 64% / 92% | 80% / 91% | 84% / 95% |
| C | 79% / 94% | 70% / 92% | 87% / 95% | 87% / 96% |
| Adopted fallback | 77% / 94% | 67% / 91% | 86% / 95% | 86% / 96% |

National seat-total coverage across six parties was 5/6 at 80% and 6/6 at 95% in 2022 for every variant. In 2025 the totals were 3/6 at 80% for all variants, and 4/6 at 95% in A versus 3/6 for B, C and the fallback. No variant’s held-out 2025 95% range reached Labor 94 or Coalition 43. The 2025 ranges, rounded to whole seats, were A **69–91 / 47–72**, B **69–92 / 44–71**, C **70–91 / 46–71**, fallback **70–90 / 46–71**. The 2022 Independent range remained 0–10 in every variant. See [fold metrics](held_out.csv), [national intervals by grid point](national_grid.csv), [primary coverage](primary_grid.csv), [complete grid scores](grid_scores.csv) and [winner calibration bands](winner_probability_bands.csv) for exact unrounded values and sample sizes.

## Release and website

The [release runs](RELEASE_RESULTS.md) use 10,000 draws with seed 20261014 and the adopted 1.5× independent factor. The current polling run keeps the Phase 4 targets at a 16-month horizon. The ON 28 stress scenario uses election-day uncertainty. The [methods note](../phase4b/METHODS_NOTE.md) reports held-out coverage.

The read-only website audit found the preview and production `CALCULATOR` service bindings in `deployment/wrangler.{preview,production}.jsonc`. The services `on-the-margins-calculator-preview` and `on-the-margins-calculator-production` run the `Calculator` Durable Object and standard-2 `otm-calculator` container. The currently pinned bundle is Victoria, in `data/browser-calculator`; the stock request schema has no jurisdiction selector and validates draws of zero or 500. The scheduler also expects the configured model version in the result. The federal UI uses the shared API and does not yet have a verified federal backend.

The local server gate uses the actual checked-in private HTTP handler, queue, frozen-bundle verifier and subprocess adapter, with a scratch federal bundle and a fixture-only 50-draw whitelist. It verifies engine identity and compares the returned JSON to a direct bridge run, with a 1e-10 absolute tolerance for numeric values. A live federal coordinator path is a relaunch prerequisite. The [relaunch checklist](../RELAUNCH_CHECKLIST.md) records the service and proposes an initial server cap of 100 draws at about 38 seconds of native compute, ahead of real-container benchmarking.

All six local private-server cases matched the direct federal bridge, with zero measured numeric difference. The stock Victoria validator rejected the 50-draw request as expected. The local 50-draw submissions took 22–32 seconds under concurrent development load. These are native host measurements, separate from any production container benchmark. The optional hosted gate is implemented but was not run because the checked-in service has no federal route. [Private-server fixture results](server_fixture_parity.csv)
