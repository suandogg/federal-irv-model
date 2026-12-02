# Phase 3 owner review

## Federal endpoint evidence

The build reads the Task D AEC 2022/2025 primary-origin endpoint extract. An observation must identify both final candidates and a nonzero origin denominator. It retains votes, year, seat, official origin party, final pair and source link. For pooled category endpoints, votes are first aggregated within each seat-election and then seats receive equal weight within their election vintage. The 2022 weight is half the 2025 weight. Coalition-party fits require matching official party evidence; the merged Coalition profile can use either party. Existing observed seat and candidate transfer precedence is preserved.

The Greens-to-ON centre is **12.5009%**. Weights are **80% Hunter's 2025 primary-origin endpoint (12.6116%)**, **15% federal wider fields (11.3950%)** and **5% WA wider fields (14.0472%)**. The SA open-card whole-pile mean of **20.1065%** acts as an upper bound with zero averaging weight. Hunter is regional and metropolitan Greens flows to One Nation are likely lower. Available evidence does not quantify that gap. [Weights](greens_weights.csv) · [AEC results](https://results.aec.gov.au/31496/Website/HouseDownloadsMenu-31496-Csv.htm)

Hunter's National endpoint takes priority over the federal whole pile and WA for the National and merged Coalition ALP–ON centres, now **82.9423%**. The borrowed ALP–GRN–ON profiles retain the original 0.85 scale. There is no matching Liberal or IND–ON Coalition endpoint in the 2022/2025 extract. The Phase 3 by-election records remain in their existing roles. The two-candidate evidence cannot identify transfers in wider fields. [Directional changes](directional_changes.csv) · [Endpoint records](directional_endpoint_evidence.csv)

All off-diagonal category IDEOLOGY coefficients have 2025 category support. The endpoint audit found 17 category and final-pair combinations where the generic fitted prior had to extrapolate and the endpoints supplied direct evidence. These use a separate two-candidate lookup so that the alternative final-pair data does not change unrelated wider-field ratios. The only subgroup off-diagonal cell with zero observed recipient support, community-backed IND to OTH, has no matching classified endpoint. The 2025 classifications allow candidate-ID matching; the 2022 data is used at category level. [Full endpoint evidence](aec_endpoint_evidence.csv) · [Two-candidate centres](../../data/raw/IDEOLOGY_ENDPOINT_PAIRS.csv)

## Parameters and live Sheet

`K = 1` and `b = 0.9` are committed defaults, including code fallbacks. The replay sets `b = 1` explicitly.

Read-only inspection of the full 50-row live testing `FORECAST PARAMS` tab on 2 December 2026 found no `ON_GEOGRAPHY_B` row. When a refreshed tab omits it, the loader applies 0.9 and labels that fallback. An explicit valid Sheet value remains usable for exploration. The committed settings still govern release builds. [Live testing Sheet](https://docs.google.com/spreadsheets/d/11Iu9neJkvUDN0VZioO57BzzmkuGUbXqF-_ghWi2gwxE/edit#gid=2026101401)

[Every fitted share that moves by more than 2 points](flows_moving_over_2pp.csv).

At the owner's subsequent request, the row was added at `FORECAST PARAMS!A18:E18` with numeric value 0.9 and validation from 0 to 2. The saved row was verified. The fallback remains covered for workbooks that omit the row.

## Validation and scenarios

Both scenarios use 200 draws and seed 20261014. Stage 0 is the pinned `21ac4c2` baseline. Stage 1 changes the evidence, stage 2 adds `K = 1`, and stage 3 adds `b = 0.9`. There are zero central winner changes at default. At ON 28, endpoint evidence flips Corio and Spence to Labor. Shrinkage flips Lyne from ON to Coalition. Geography changes six seat winners, including Lyne returning to ON. Seven final seats differ from the baseline. The final ON 28 count is Labor 65, ON 51, Coalition 24, IND 5, Greens 3 and OTH 2. One Nation averages 47.95 seats across draws.

- [Central seats and primaries by stage](national_and_seats_by_item.csv), [division-level winner changes](winner_changes.csv), [200-draw averages](simulation_by_item.csv) and [division win-probability changes](seat_probability_changes.csv).
- [Closest ALP–ON seats at default](default_closest_alp_on.csv) and [at ON 28](on28_closest_alp_on.csv).
- [Coalition-to-ON centre ±10 points at default](default_sensitivity.csv) and [at ON 28](on28_sensitivity.csv).
- [2025 replay](replay_detail.csv) at `b = 1` reproduces all 150 winners. The maximum primary error is 0.0321 percentage points.
- [Relaunch checklist](../RELAUNCH_CHECKLIST.md).

The ON 28 simulation mean for ON moves from 50.02 to 49.73 under endpoint evidence, to 49.555 under shrinkage and to 47.95 under geography. The ±10-point sensitivity gives 45–55 central ON seats and means of 42.09–53.00. The closest ALP–ON finishes are Hughes (ALP 50.011%), Ballarat (ON 50.059%) and Eden-Monaro (ON 50.223%).
