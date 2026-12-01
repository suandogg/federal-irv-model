# Federal model Phase 3

Comparison base `f4ce487`. Polling targets, the published roster overrides and the general preference-uncertainty settings are carried through from that commit. The stress scenario uses ALP 27, Coalition 21, Greens 13, One Nation 28, IND 5.5 and OTH 5.5. Simulations use 200 draws and seed 20261014.

## 0. Roster

The default junior share is **26.5741451284%**, the median of the seven 2025 federal pairs and the Farrer 2026 pair. The senior is the historical Coalition party in a new dual contest, so Lib is senior in Farrer and Nat in New England. An explicit roster split takes precedence. For a historical pair that merges, the 2025 junior primary ratio and the junior-to-Labor origin flow determine leakage, distributed across the other projected primaries pro rata. The replay uses the historical 2025 roster.

Bendigo’s historical junior had 26.0616% of the combined Coalition primary and sent 12.5% of its primary-origin preferences to Labor in the 2025 two-party count. At default the central Coalition primary goes from **40.2183% to 38.9081%**, and the item switches the winner from Coalition to Labor. At ON 28 it goes from **30.7882% to 29.7852%**, with Coalition retaining the seat at this step. The national calibration is applied before this seat-specific roster leakage. The count and simulated primary draws use the post-leakage primaries. The website bridge’s separately assembled central primary display uses the upstream priors, so those display values can differ in a merged seat.

## 1. Coalition to One Nation

The reversed ON-to-Coalition special prior was removed. The [evidence table](coalition_on_evidence.csv) and [sources](SOURCES.md) record the direction, field, denominator, weights and card status. Hunter’s National whole pile went 80.08% to ON in an ALP–ON final pair. Farrer’s Liberal pile went 61.94% to ON against IND. The observed Farrer National exclusion was earlier, with the Liberal still alive. Secret Harbour’s Liberal whole pile went 58.97% to ON against Labor. Transfers vary materially with the field. Reverse-direction evidence does not inform the fit.

| Remaining field | Liberal centre / SD | National centre / SD | Merged Coalition centre / SD |
|---|---:|---:|---:|
| ALP + ON | 68.6% / 10 pp | 80.1% / 10 pp | 72.8% / 15 pp |
| ALP + GRN + ON | 55.5% / 15 pp | 68.1% / 15 pp | 61.9% / 15 pp |
| IND + ON | 63.3% / 10 pp | 61.9% / 15 pp | 61.9% / 15 pp |
| Wider | 35.3% / 15 pp | 23.5% / 10 pp | 20.6% / 15 pp |

Observed exact candidate/seat transfers retain priority. One nationally correlated normal shock per stochastic replicate applies to the fitted shares, with each profile’s own spread. These are transport estimates with explicitly wide judgement-based spreads. The ALP–GRN–ON profiles lack direct central evidence. SA open cards inform lower bounds. Victoria 2026 and NSW 2027 have reserved rows.

## 2. Ideology

Fitted conditional multinomial shares from the 2025 category evidence, one observation per available seat-field and half a pseudo-seat on the old prior per origin. Subgroup fits use individually excluded candidates and require eight exclusions, with three pseudo-seats on the new category prior. Nine subgroups qualify. Each unobserved cell is constrained by the stated regularisation assumption. The comparable 2022 candidate-level category data were unavailable. [Old/new cells and sample sizes](ideology_cells.csv) and the [in-sample ranges](observed_range_check.csv) cover the whole table. In-sample prior violations fell from **64 of 111** field-recipient cells to **32 of 111**. Against other seats’ ranges in held-out folds, violations fell from **486 of 1,716** cells to **52 of 1,716**. Single-observation fields without a comparable training observation are excluded from the latter denominator.

## 3. Missing matrix entries

The protected-entry floor was retired. Missing alive-party shares are supplied by the fitted field prior, preserving the missing mass during supported AEC blending. The conditional Greens-to-ON prior in an ALP–ON final pair changes from **10.5% to 17.32%**. The weighted estimate uses 12 directly matching SA exclusions (20.11%, weight 65%), 41 federal whole-pile wider-field exclusions (11.39%, 25%) and 11 WA wider-field exclusions (14.05%, 10%). There was no matching 2025 federal ALP–ON final-field Greens exclusion. The Secret Harbour early-booth primary-origin figure is recorded separately. The weighting across different fields is an explicit assumption. Exact observed and pooled evidence still follows its existing precedence.

## 4. Shrinkage

Recommendation **K = 1** among the tested values 0, 0.25, 0.5 and 1. The committed runtime remains **0.5**. The classic posterior held-out Brier at 0.5 improves from 0.02979 to 0.02938 across 527 observations; at 1 it improves from 0.02977 to 0.02875. Shadow manual-evidence Brier at 0.5 improves from 0.03457 to 0.03416; at 1 it improves from 0.03453 to 0.03363. The refitted ideology-only shadow score is 0.02873, though its absolute error is higher than the classic posterior’s. The recommendation is for the existing pooling approach. Only eight classic observations had exactly one same-field training seat. The two supplied validators re-fit the prior within every fold and evaluate category pooling. The separate runtime range audit exercises actual Phase 3 count paths, including the floor and directional-pool changes.

## 5. Validation and scenarios

- [National primaries and central seat counts](national_and_seats_by_item.csv), [division-level changes](winner_changes.csv) and [200-draw means by item](simulation_by_item.csv). Stage 0 is the base and stage 1 is item 0. Stages 2–5 correspond to items 1–4. Item 4 leaves outputs unchanged.
- [Source and origin provenance shares](provenance_shares.csv), [deciding transfer sources](deciding_transfers.csv) and [observed-range check on actual transfers](runtime_observed_range_check.csv). Transferred ballots are seat-normalised and summed across natural-count rounds.
- [Closest ALP–ON finals at default](default_closest_alp_on.csv) and [at ON 28](on28_closest_alp_on.csv), up to 15 available per scenario. [Highest ON primaries at default](default_top_15.csv) and [at ON 28](on28_top_15.csv).
- [Coalition→ON centre ±10 points at default](default_sensitivity.csv) and [at ON 28](on28_sensitivity.csv), including central outcomes and 200-draw averages. Exact observed flows are unchanged by this sensitivity.
- [2025 replay by seat](replay_detail.csv). The replay is run with the historical roster and ON geography `b = 1`.

The website preparation script archives all committed raw and derived inputs, including the new preference files. Its two draw-observer anchors still match. No website repository changes are needed to package these inputs.

At default, Bendigo is the only central winner change. The Phase 3 central totals are ALP 94, Coalition 44, Greens 1, ON 0, IND 9 and OTH 2. At ON 28, nine central winners differ from the base. The individual steps change 1, 7, 3, 2 and 0 winners respectively, including two seats that switch back. The final central totals are ALP 65, Coalition 21, Greens 3, ON 55, IND 4 and OTH 2. The ON mean moves from 52.21 to 50.02. The ±10-point sensitivity puts ON at 47 to 61 central seats and 44.00 to 55.47 in the 200-draw means. [Seat win-probability differences by stage](seat_probability_changes.csv).

At ON 28, the directional profiles account for 21.9% of transferred mass, compared with 12.0% from the narrower reversed prior before Phase 3. Estimated prior mass falls from 23.1% to 15.0% at ON 28 and is about 0.02% in both default runs. This attribution uses diagnostic mixture weights, excludes separately modelled directional transfers, and approximates prior mass in posterior matrix blends. The count-path range check found 94 out-of-range cells before and 88 after at default, and 270 in both ON 28 runs. Range exceptions for sparse fields remain unsurprising because a single historical result gives a zero-width range. [Estimated prior provenance](ideology_provenance_shares.csv).

The historical replay matches all 150 winners. The largest absolute primary error is 0.0321 percentage points, within the 0.5-point tolerance. The experimental nearest-field validation now reports its grid optimum at 100 under the refitted prior, compared with 5 under the historical prior. Nearest-field settings are outside the shrinkage recommendation in item 4 and were left at their existing values.

The first full-suite run caught a subgroup-parameter serialisation error in Streamlit’s downloadable reproduction manifest. The subgroup parameters now use nested string-keyed maps, preserving the fitted shares and count behaviour.
