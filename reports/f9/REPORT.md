# Federal origin tracking review

## 0. Phase 3 corrections

The merged LNP/CLP profile equally weights the corresponding Liberal and National centres. The merged ON share is **75.7845%** in ALP–ON and **62.9755%** in ALP–Greens–ON. The National ALP–ON centre stays at **82.9423%**. The merged spread is the larger component spread in each field. The [Queensland comparison](qld_alp_on_correction.csv) lists every division with an ALP–ON final before or after the correction.

Endpoint profiles now use the pooled evidence rule with `K = 1` and the observed recipient dispersion across matching seat-elections. A single seat-election contributes half the weight. [All shifts over two points](endpoint_changes_over_2pp.csv).

The AEC TCP preference-flow tables matched 38 recipient rows for 19 originating candidates in four divisions. This includes both directions for each Hunter endpoint. Verified status is recorded in the Phase 3 endpoint evidence and the [verification extract](verified_endpoints.csv). Sources are the AEC [Hunter](https://results.aec.gov.au/31496/Website/HouseDivisionPage-31496-126.htm), [Bean](https://results.aec.gov.au/31496/Website/HouseDivisionPage-31496-318.htm), [Canberra](https://results.aec.gov.au/31496/Website/HouseDivisionPage-31496-101.htm) and [Banks](https://results.aec.gov.au/31496/Website/HouseDivisionPage-31496-103.htm) division pages.

## 1–2. Parcel engine and identification

The opt-in flag is `ORIGIN_TRACKING = 1` in FORECAST PARAMS. It changes the natural count in central runs and simulations. The default is 0, including when an older Sheet snapshot omits the row. The existing forced ALP–Coalition 2PP series remains a separate category-based comparison. Each candidate's pile starts with one parcel for that candidate's own primaries. At each exclusion the engine moves every origin separately, maintaining origin and recipient candidate identity. Central traces include holder, origin, recipient, amount, evidence status and observation count. Draws use the same allocation while omitting detailed parcel traces from the return payload.

Training uses both AEC elections in [Task D](../../../analysis/origin_flows_2026_12/SOURCES.md). Pure piles identify direct routes. Where the holder's own primaries have an exact final endpoint, that observed row is fixed when reconciling the last pile. Other rows at an observed exclusion are jointly reconciled with iterative proportional fitting to the origin balances and actual recipient totals. Known endpoints seed the allocation where the two candidates are alive. Estimates do not treat an endpoint as the observation of an intermediate route. The one archived aggregate discrepancy is a one-ballot increase between the reconstructed and published excluded pile in New England 2022. The training allocation follows the published transfer total there.

The profiles pool by holder category, origin category and remaining field. Recipient candidate identity stays explicit during counting, including when two candidates share a category. Direct self-origin profiles apply only when the excluded holder is the first-preference candidate. The [fitted route table](../../data/derived/ORIGIN_ROUTES.csv) records status and number of seat-election observations per profile. Matching direct, final endpoint and latent profiles receive weight `n/(n+k)` with 4, 8 and 12 holder-prior seat equivalents respectively. If neither a matched profile nor endpoint is available, the route uses the holder distribution and records zero observations. Latent and endpoint simulations add origin/recipient log-weight SDs of 0.25 and 0.12 using shared national preference shocks when preference uncertainty is active. These widths are provisional.

## 3. Validation

[Held-out detail](holdout_detail.csv) and [summary](holdout_summary.csv) use the same candidate roster and official primaries for both engines. The comparators use only transfer information from training seats. Within 2025 each seat is held out in turn. The natural count predicts both the exclusion order and final pair. A close seat has an observed winner share under 52%. Margin error uses a negative predicted margin if the winner is wrong. The matching-pair columns show the subset with the correct finalists.

| Holdout | Winners, holder → parcel | Close winners, holder → parcel | Close margin MAE, holder → parcel |
|---|---:|---:|---:|
| 2022 → 2025 | 144/150 → 144/150 | 13/14 → 13/14 | 1.66 → 1.45 pp |
| 2025 → 2022 | 144/151 → 145/151 | 8/13 → 8/13 | 1.46 → 1.35 pp |
| 2025 leave one seat out | 144/150 → 144/150 | 14/14 → 14/14 | 1.74 → 1.70 pp |

The 2025 replay reproduces all 150 candidate winners in both modes. Replay retains exact historical aggregate transfers when the roster matches and all candidate primaries are within 0.05 points of the observed shares. The parcel composition under that constraint is estimated. Held-out tests give the independent check on generalisation.

[Task D counterfactual](task_d_counterfactual.csv): parcels restore all six winners when preceding observations and the final pair are held fixed. A trained whole-pile holder profile also restores six. Across these six, parcels reduce absolute margin error in four seats relative to that benchmark. Moore remains close, with a predicted winning margin of about 0.009 points.

## 4–5. Performance, scenarios and release

Run time for 200 draws on the development host was **63.5 s holder vs 71.9 s parcel** at default and **93.5 s vs 99.1 s** at ON 28. These forecasts ran concurrently, so absolute times include host contention. The real website bridge, executed in native Python against the frozen snapshot, took **15.5–15.6 s holder vs 16.2–16.3 s parcel** for the two fixed-seed 20-draw scenarios. Both modes returned about **65 KB** of uncompressed JSON. The approximate relative slowdown was 4–5% in the bridge check. Browser WebAssembly timing was outside this measurement. If a future browser run is more than twice as slow, compare fewer draws and precomputed route weights before moving away from holder mode. [Holder bridge timings](parity_holder_bridge_metrics.csv) · [Parcel bridge timings](parity_parcel_bridge_metrics.csv)

Stage 0 is `690c175`; stage 1 changes the priors with holder mode still on; stage 2 switches on parcels. The default and ON 28 simulation runs use 200 draws with seed 20261014. The corrections alone change no central winners. With parcels enabled, **three** default seats and **seven** ON 28 seats change relative to `690c175`. In ON 28 the central ON total goes from **51 to 53**, and the mean from **47.955 to 49.65** relative to the corrected holder run. The directional ±10-point sensitivity moves the parcel-mode central ON total from **47 to 58** and its mean from **44.48 to 54.27**. The three closest modelled ALP–ON finals in the ON 28 scenario are Bass, Hughes and Ballarat.

- [Central seats and primaries](national_and_seats_by_item.csv), [seat changes](winner_changes.csv), [200-draw means](simulation_by_item.csv) and [division win-probability changes](seat_probability_changes.csv).
- [Closest ALP–ON seats at default](default_closest_alp_on.csv) and [at ON 28](on28_closest_alp_on.csv).
- [Sensitivity at default](default_sensitivity.csv) and [at ON 28](on28_sensitivity.csv).
- The frozen-snapshot parity gate produced zero differing seats for both switches, on both the zero-SD and fixed-seed checks. [Holder parity](parity_holder_summary.csv) · [Parcel parity](parity_parcel_summary.csv)

**Recommendation for launch:** keep `ORIGIN_TRACKING = 0` and retain the opt-in for review. Parcel mode improves held-out margins in every fold, with the same close-seat winner accuracy and only one additional correct winner overall. The remaining route uncertainty and magnitude of scenario changes warrant reviewing the opt-in output ahead of any launch default change.

The closest holder-mode ALP–ON seats are also available [at default](default_holder_closest_alp_on.csv) and [at ON 28](on28_holder_closest_alp_on.csv).
