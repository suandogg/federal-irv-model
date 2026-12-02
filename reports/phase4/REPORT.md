# Federal uncertainty overhaul

## 0. Parcel default

`ORIGIN_TRACKING` defaults to 1 in the committed settings and the code fallback. The live testing tab initially had no row. At the owner’s subsequent request, row 19 was added with numeric value 1 and a 0/1 dropdown. The saved row was checked in the Sheet. Historical replay still sets the ON geography slope to 1 explicitly. [Live setting](https://docs.google.com/spreadsheets/d/11Iu9neJkvUDN0VZioO57BzzmkuGUbXqF-_ghWi2gwxE/edit#gid=2026101401&range=A19:E19)

## 1. National polling error

Each of eight federal elections contributes one average per horizon. The final average uses poll midpoints in the last seven days. Longer averages use a 42-day window ending six, 12 or 18 months before the election. Pollsters contribute their latest available observation within each window and midpoint weights decay over time. Publication dates were unavailable in the archive, so midpoint is the timing proxy. The final RMSE sets the election-day scale and a nonnegative linear variance slope fits longer-horizon errors. RMSE around zero retains historical bias as uncertainty while leaving the scenario centre untouched. The party correlation matrix is estimated from standardised residuals and shrunk 55% toward independence because the election sample is small. The correlated shocks are applied in log-share space and normalised to 100, with a three-point denominator floor for low-polling parties. An explicitly zero target remains zero.

Direct observations of independently reported IND shares were unavailable in the historical archive. IND and OTH errors are conditional on splitting the combined residual with the previous election’s IND share. For the first cycle the proxy uses a 21% starting split. ON is scored only when named separately. The high-support ON floor of 4.5 points on election day is judgement-based and reaches full weight at 20% national ON. It adds to the horizon variance in quadrature. Minor-party poll error at current levels remains weakly identified. [Election and horizon errors](national_poll_errors.csv) · [Horizon summary](national_poll_horizons.csv) · [Fitted inputs](../../data/raw/NATIONAL_ERROR_MODEL.json)

## 2. State and division variation

State deviations are state swings minus the national swing, using formal-vote totals. Seat residuals subtract the corresponding state swing, use unchanged state-and-seat names, and stratify by party, geographic class and continuity of the leading candidate. Sparse cells shrink to the party width with 20 seat equivalents. An election/state/class pairwise covariance estimate supplies a shared class shock. The independent width is reduced to account for that variance. Leave-one-election-out log scoring prefers Student-t with four degrees of freedom for every party except ALP, for which six won. The runtime treats current holders who are not listed as retiring as incumbents and uses the conservative change stratum elsewhere. It preserves the primary builder’s existing structural zeros and equal-seat column balancing. [State and seat residuals](geography_residuals.csv) · [Tail comparison](seat_tail_validation.csv) · [Fitted inputs](../../data/raw/GEOGRAPHY_ERROR_MODEL.json)

## 3. Preference and parcel uncertainty

The fitted exact/pooled/fallback log-SDs are **0.249 / 0.172 / 0.199**, compared with **0.05 / 0.10 / 0.20**. Exact uses comparable holder fields within seats and has 1,180 matched log coordinates. The pooled fit uses 107 field-level coordinates. The fallback uses the upper quartile of the pooled difference magnitude. Removing the independent ON-by-class preference shock avoids assigning a separate preference effect from the same sparse comparisons. Parcel inferred/endpoint log-SDs go from **0.25 / 0.12** to **0.161 / 0.106**, using 267 and 36 matched coordinates. Paired log changes receive a one-point pseudoshare for stable logs, and the difference scale is divided by √2. Some exact differences reflect candidate replacement as well as election-to-election variation.

The Coalition-to-ON national shock retains its 10–15-point spreads. Different fields, card regimes and jurisdictions dominate comparisons. Hunter provides the same-field federal National endpoint, and Farrer informs a different Liberal field. The evidence cannot estimate a stable cross-election SD for those profiles. [Fitted preference evidence](preference_fits.json) · [Phase 3 evidence](../phase3_2026_12/coalition_on_evidence.csv)

## 4. Structural uncertainty

The national draws have centres of **0.90** for ON geography, **12.50%** for Greens → ON and **26.57%** for the default Coalition junior share. Their respective SDs are **0.0714**, **3.88 points** and **14.48 points**, with bounds of 0.76–1.04, 0–20.11% and 0–50%. Geography and Greens spreads translate the available range/upper reference into a nominal two-SD bound. The junior spread is the cross-contest SD from eight pairs, and explicit roster splits still take precedence. The [inputs](structural_fits.json) include all eight shares. The ON 28 paired ablations compare national seat differences and changes in majority probability under the same seed.

## 5. Historical calibration

The diagnostic uses 200 parcel-mode draws per election and model. National and geographic widths are fitted on earlier elections only. It maps previous primary geography by named division, uses the known historical candidate field, and compares the actual winning candidate and margin. Its preference centre uses the other AEC election as the held-out donor, including 2025 transfers in the 2022 cross-evidence diagnostic. This is a residual backtest with a historical primary builder and fixed held-out preference centres. It does not reproduce the current 2028 candidate and structural assumptions. Candidate winner Brier is the sum of squared multiclass errors per division. [Primary and margin coverage](historical_coverage.csv) · [Winner Brier](historical_winner_brier.csv) · [Probability bands](historical_calibration_bands.csv) · [Seat-total intervals](historical_seat_totals.csv)

## 6. Scenario and release recommendations

The refreshed national polling scenario uses **ALP 26.62, LNP 22.91, GRN 13.78, ON 26.29, IND 5.07 and OTH 5.33**. The live extract has 160 eligible polls, of which 41 reported the IND/OTH split, and the latest fieldwork is 15 November. The run uses 16 months to election and the owner-approved poll-based IND/OTH split. The two other scenarios use day-of-election uncertainty because they are fixed scenario centres. [Refreshed targets and frozen comparison](current_polling.json)

Recommend opening the app on date-stamped current polling with its election horizon displayed. Keep the 2025 result as a selectable replay reference. This phase retains the existing initial primaries pending the relaunch change. The scenario reports contain seat totals, per-seat probabilities, 15 closest central margins and minority support arithmetic. A support route shows enough seats to reach a majority if those members agree. It does not assign a probability to negotiations.

### Fitted primary widths

Order is ALP / Coalition / Greens / ON / IND / OTH. Figures are inputs in percentage points before the national softmax and local balancing.

| Component | Old | Fitted |
|---|---|---|
| National, final week | 2 / 2 / 1 / 3 / 1 / 1 | 1.77 / 1.48 / 0.90 / 1.02 / 1.76 / 1.48 |
| National, 12 months | Same as final week | 4.01 / 4.18 / 1.55 / 2.55 / 1.88 / 2.25 |
| State | 0.75 for each party | 3.28 / 2.97 / 1.56 / 1.50 / 2.05 / 4.22 |
| Seat after state, before splitting the group variance | 1.50 each | 4.01 / 4.01 / 2.22 / 3.38 / 7.96 / 3.39 |
| Within-state seat class | None | 0.76 / 0.45 / 0.25 / 1.22 / 1.88 / 1.18 |

The estimated ALP–Coalition shock correlation is −0.30 and ON–OTH is +0.13. The base ON widths in the table use historical support levels. The high-support ON assumption uses the 4.5-point day-one floor separately and the same fitted horizon variance.

### Coverage and current polling

| Election | Winner Brier, old → fitted | Margin 80%, old → fitted | Margin 95%, old → fitted |
|---|---:|---:|---:|
| 2022 | 0.218 → 0.210 | 54% → 67% | 65% → 87% |
| 2025 | 0.224 → 0.221 | 39% → 56% | 55% → 79% |

Margins remain overconfident, especially under two points in 2025 (36%/64% coverage for nominal 80%/95%). The 2025 95% seat-total intervals missed Labor’s 94 seats, the Coalition’s 43 and the Greens’ one seat. The 2022 IND 95% range of 1–9 misses the actual 10 seats. Individual OTH intervals cover more often than their nominal levels. Statistically different behaviour across parties and only two validation elections argue against describing the probabilities as fully calibrated.

At refreshed current polling, the old and fitted ON 90% intervals are **20–62** and **12–72** seats. The fitted estimates from 200 draws are **27.5% Labor majority, 2% Coalition majority, 2% ON majority and 68.5% hung parliament**. The same scenario under the old spreads gives 19.5% Labor majority and 80.5% hung. Probabilities are conditional on the polling inputs, fitted spreads and modelled candidate fields, with considerable finite-draw uncertainty.

- [Seat totals in all scenarios](scenario_seats.csv) · [Majorities and minority support routes](scenario_government.csv) · [Realised national draw widths](scenario_national_draws.csv)
- Closest central seats under [default](results/default_fitted_200/closest.csv), [ON 28](results/on28_fitted_200/closest.csv), and [current polling](results/current_fitted_200/closest.csv).
- [Paired structural ablations](structural_ablation.csv). In ON 28, omitting geography, Greens transfers or the junior split changes ON by **1.05 / 0.31 / 0.09 seats per paired draw** on average. The probability of any party majority changes from 20.5% to **19.5% / 21.0% / 20.5%**, respectively. These differences are small relative to the 200-draw precision.

## 7. Performance

The scratch website fixture exercised the actual Python bridge in the pinned Pyodide 0.29.2 worker. The browser took **11.0 s** for 20, **35.2 s** for 50, and **132.7 s** for 200 draws. Initialisation took 6.3 s and the asset bundle was 1.43 MB. The 200-draw browser response was about 74 KB. The app’s current website worker is a server transport, so these are measurements of the browser-Wasm option. Native bridge timing and comparable engine timing depend on concurrent load. The benchmark snapshots precede the final historical party-alias correction but use the same simulation code. [Browser timings](browser_timings.json) · [Native bridge timings](native_bridge_timings.json)

Cap interactive browser-Wasm previews at **50 draws** for relaunch and precompute release polling probabilities with at least 1,000 draws. At 50 draws, Monte Carlo error alone can be about seven points for a 50% probability. [Relaunch checklist](../RELAUNCH_CHECKLIST.md)

The fitted current-polling engine took about **74 seconds for 200 draws** in the final scenario batch. The separate **1,000-draw** native model run took **439 seconds** under concurrent development load. The native website bridge took **3.1 seconds** for the central count, **8.8 seconds** for 20 draws and **137 seconds** for 200, also under concurrent load. These are elapsed host timings, with potential differences in cold loading and contention. [Native 1,000-draw receipt](native_1000_timing.json)
