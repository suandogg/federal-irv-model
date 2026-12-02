# Federal calibration follow-up

Each historical configuration uses 200 draws per election with the same seed as Phase 4 and the same test candidate fields. The [stage table](calibration_by_stage.csv) includes overall and close margins, mean primary coverage across the six categories, and candidate-winner Brier scores. Each stage folder also has the by-party coverage, all candidate probability bands and the seat-total intervals. The [joined seat-total table](seat_totals_by_stage.csv) preserves unrounded empirical quantiles.

| Cumulative stage | 2022 close 80% / 95% | 2025 close 80% / 95% | 2022 / 2025 Brier |
|---|---:|---:|---:|
| Phase 4 baseline | 69% / 85% | 36% / 64% | .210 / .221 |
| 1. Preference and parcel shocks | 69% / 85% | 36% / 64% | .206 / .221 |
| 2. National Student-t | 69% / 85% | 36% / 71% | .205 / .222 |
| 3. Independent wave | 69% / 85% | 36% / 71% | .206 / .222 |
| 4. Widening, fitted on the other election | 85% / 85% | 43% / 79% | .217 / .226 |
| Pooled release fit evaluated on its training elections | 85% / 85% | 64% / 93% | .217 / .233 |

## 1. Preference uncertainty

The historical parcel count uses the runtime preference and structural samplers. The common national Coalition-to-ON deviate and Greens-to-ON structural deviate are applied to the historical holder centre. Known historical candidate and split information is preserved. A tied prior split can use the shared junior draw. Historical holder profiles are pooled from the other election, so they do not exercise seat-specific exact-count evidence in the same way as live forecasts. Preference source selection and parcel routing remain that of the historical backtest. This tests the runtime perturbation law around held-out historical centres. The historical builder remains an approximation to the current production candidate geography, with 2025 preference data serving as the held-out donor for the 2022 run. Close coverage was unchanged. Overall margin coverage moved from 67%/87% to 68%/89% in 2022 and from 56%/79% to 57%/81% in 2025.

## 2. National tails

Hold out the entire election before fitting national covariance, day widths and horizon growth. Use centred compositional log-share contrasts over reported or inferred components and score the normal and variance-matched multivariate Student-t alternatives on identical held-out observations. The mean log scores were **−4.103 normal, −1.848 t4, −1.792 t6 and −1.905 t10**. Adopt **t6** with one common chi-square scale on the correlated innovations. The number of independent elections is eight. Horizon observations within each election overlap. At this stage the 2025 95% totals were ALP 70–91.0, Coalition 46.0–70 and Greens 2–6, still missing the actual 94, 43 and 1. [Tail scores](national_tail_scores.csv)

## 3. Independent wave

The national IND wave SD is **7.08 points at unit loading**, estimated from variation in the average residual among previously strong IND seats and adjusted for within-election sampling variation. The historical sample is small and the early collapses of strong Independent campaigns affect this SD. Loadings combine a support gate, the Phase 4 class and the Task C rank percentile. The held-out forecast uses prior vote ranks as the historical proxy for Task C, preserving the test elections’ eligibility information without importing the future ranking. Seat totals and national IND totals are balanced as in Phase 4, so the wave changes where Independent support lands. The 2022 95% IND range goes from **1–9** in Phase 4 and **0–9.0** after the tails step to **0–10** with the wave. Brier rises about .001 in 2022 at this step and stays close to unchanged in 2025. No candidate-appearance draw was added. [Historical wave donors](ind_wave_donors.csv)

## 4. Empirical residual factor

The 100-draw tuning grid measured squared coverage error, prioritising close margins and penalising deviations in overall margins and primaries. The grid was 1 to 2 in quarter-point steps. The training election chose **2.0 for held-out 2022** and **1.5 for held-out 2025**. The pooled fit chose **2.0**, the cap, and the pooled replay is reported separately from the stacked held-out evaluation. No separate preference multiplier was identifiable, so only the independent local primary residual is scaled.

In the held-out tests, overall 80%/95% margin coverage is **85%/93% in 2022** and **67%/91% in 2025**. Mean primary coverage is **90%/96%** and **86%/96%** respectively. The pooled release fit improves 2025 close margins further to **64%/93%**, at the expense of broad 2025 primary coverage of **91%/98%** and a worse election Brier score. A single wider distribution cannot fully resolve the calibration gap. The pooled-release 2025 95% totals still miss ALP and Coalition, while the Greens range reaches one. The wider primaries and remaining close-seat undercoverage should accompany published probabilities. [Tuning grid](widening_grid.csv) · [Factor choices](widening_choice.json)

## 5. Release runs

The parent produces every random draw in serial seed order. A bounded queue sends immutable draw inputs to native process workers and returns each count in its original order. Tests compare all serial and parallel CSV bytes and manifest content excluding the wall-clock timestamp. The two release scenarios use parcel counts, seed 20261014 and 10,000 draws. Current polling uses the Phase 4 approved aggregate with its 16-month horizon. ON 28 is the fixed stress case with election-day uncertainty.

The reported minority figures measure whether a support route can reach a majority in the chamber. They do not assign odds to negotiations. The website checklist requires a minimum of 10,000 draws for published probabilities.

## 6–7. Methods and website

The [plain-language methods note](METHODS_NOTE.md) is ready for the methods page. The configured federal worker is a **server transport**. The UI starts `./worker.mjs`, the build supplies `assets/calculator/worker.mjs`, and that worker submits `POST /api/scenarios` and polls the returned job. The Pyodide benchmark from Phase 4 was a separate browser trial. The configuration and 50-draw parity gate are documented in the [relaunch checklist](../RELAUNCH_CHECKLIST.md).

The [release results](RELEASE_RESULTS.md) report the headline Monte Carlo errors and elapsed run times. The [interval table](release_seat_intervals.csv) supplies 80%, 90% and 95% seat intervals.
