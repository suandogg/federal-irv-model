# Coalition to One Nation transfer revision

This local trial starts at published Federal model commit `9811244`. It uses the frozen 164-poll release inputs, the original 10,000-draw settings and the original seed. The comparison uses the saved published forecast and draws. There is no forecast release or deployment.

## Evidence and fit

- Removed the open-card lower-bound rule and its compulsory +3 percentage-point uplift. The observed directed whole-pile transfers at Secret Harbour (59.0%, Liberal to ON against Labor) and Farrer (61.9%, Liberal to ON against an Independent) do not support a blanket assumption that directed shares exceed the SA whole-pile results. Farrer has a different final pair. The old “open-card” label for the South Australian Liberal observations was also inaccurate for the audited cards.
- SA 2026 Coalition rows enter the central fit at a state weight of 1, multiplied by 0.75 for an unverified card or 1 for a verified ON-first ranking among the remaining candidates, and by the existing two-year half-life. All 25 relevant Liberal cards rank One Nation ahead of the other survivors. The 11 ALP+ON cards have 11 directed observations, the ALP+GRN+ON cards have 13, and IND+ON has one. See [card audit](data/ecsa_2026_liberal_card_audit.csv) and the [official ECSA registry PDF](https://www.ecsa.sa.gov.au/images/2026SE/How-To/Binder-AllHowToVoteCards-SingleFile.pdf). Card ranking is evidence of the recommendation, not of ballot compliance.
- Kept the adopted 74.16% National ALP+ON centre and its existing minimum spread. Its original shrinkage rationale was 50% Hunter's primary-origin 82.94%, 25% WA's 62.14% conditional state-count comparator, 25% the previous 68.63% Liberal centre. The revised fit leaves this adopted number fixed.
- The merged profile is 81.8979% Liberal and 18.1021% National, the previous review's first-preference-weighted allocation (4,007,768 and 885,849 votes). Country Liberal votes remain separately registered and outside this two-party weight denominator. The runtime uses verified Queensland room affiliations where available, with the merged profile as the fallback for unverified affiliations. The [candidate-by-candidate mapping](../../data/raw/QLD_2025_COALITION_PARTY_ROOMS.csv) records the evidence status and provisional Liberal vote weights individually. It does not change official candidate party codes.
- A seat-type split is planned once the 2026 Victorian distributions are added.

Support in the LP fit is the number of contributing count observations. The merged profile combines estimates and its summed support can overlap, so that figure is not an independent sample size. The National ALP+ON support field counts direct same-field observations, while the shrunk centre also uses indirect evidence.

## Reproduce the full check

Run `build_directional_evidence.py` from the isolated trial, with the saved ECSA counts in the adjacent `analysis/three_cornered_2026_12/data` folder. Then run `run_directional_review.py` using the website's frozen `forecast.json` and the corrected bundle's `inputs.json`. Finally, pass the website repository and the completed trial output directory to `compare_directional_review.py`. The resulting files include party ranges, government arithmetic, central changes, national two-party estimates and each party/division probability move over five points.

Validation before the revised run: a separate replay of the unmodified pinned code reproduced the first 20 published seat-count draws exactly. The revised trial checks the same 150-seat roster, release targets, seed and draw count. Published national two-party values are central counts. The revised draw percentiles are extra diagnostic results, with no published draw-percentile counterpart.

## Nationals three-way analogue

For Labor, Greens and One Nation still in the count, the National profile uses
`0.7416 × (Liberal ALP+GRN+ON ÷ Liberal ALP+ON)` with a spread of 15 percentage points.
The derived analogue has zero direct same-field National observations. Its
relative field effect is borrowed from Liberal transfers while the level is
anchored to the Nationals two-candidate estimate. The fit remains interim
pending the 2026 Victorian distributions.
