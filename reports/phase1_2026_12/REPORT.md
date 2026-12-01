# Phase 1 combined rerun

Runs use the audit scenarios, the committed CSVs, taper off, and supported-AEC preference calibration enabled. The simulation uses 200 draws with seed 20261014. Party vectors are ALP, LNP, GRN, ON, IND, OTH in that order.

| Scenario | Equal-seat primaries at bf677d1 (%) | After item 1 and at Phase 1 head (%) |
|---|---|---|
| Default | 34.865, 31.489, 12.146, 6.182, 6.915, 8.402 | 34.56, 31.82, 12.20, 6.40, 7.27, 7.75 |
| ON 28 | 27.489, 20.688, 12.786, 26.686, 6.246, 6.105 | 27, 21, 13, 28, 5.5, 5.5 |

| Scenario | Central seats at bf677d1 | Central seats after items 1–7 | Simulation mean seats after items 1–7 |
|---|---|---|---|
| Default | 94, 41, 1, 0, 12, 2 | 92, 43, 1, 0, 12, 2 | 91.06, 41.76, 1.55, 0.06, 13.61, 1.98 |
| ON 28, b = 1.0 | 62, 34, 3, 40, 9, 2 | 55, 29, 3, 57, 5, 1 | 58.24, 26.84, 3.48, 53.95, 6.08, 1.43 |
| ON 28, b = 0.9 | Same baseline | 56, 29, 3, 56, 5, 1 | 58.62, 27.75, 3.62, 52.50, 6.08, 1.44 |

Sequential attribution counts central seat winners changed against the preceding commit. Item 1 changed 1 default and 10 ON 28 seats, item 4 changed 0 and 1, and item 7 changed 1 and 35. Items 2, 3, 5 and 6 changed zero House winners. The combined changes against the original baseline were 2 and 36, because some effects overlap. See `winner_changes.csv` for the seats, and `results/` for seat-level primaries, outcomes and simulation probabilities.

The 2025-cohort Senate default projection is 30, 25, 12, 6, 1, 2. The committed current-chamber reference is 29, 27, 12, 4, 1, 3. ACT has no ON-first ballot in the Senate sample, so it drops a 21.60% state target at ON 28. The ACT's three House seats have ON disabled by default. The national House ON target is still met.

`on28_top_15.csv` lists the 15 highest ON seat shares at b = 1.0 for review. National calibration follows seat-level anchoring, so corrected final shares can differ from the raw logit anchor. The existing Coalition-to-One Nation flow is still an evidence issue for a later phase.

The website draw observer matches both existing patch anchors exactly. No observer patch adjustment is required. The 2025 replay is an expected failure until the candidate rebuild, with a 0.5 pp primary tolerance and Bullwinkel named as a winner exception.

## Owner-review fix: turnout-weighted calibration

National targets are turnout-weighted shares, but item 1 calibrated equal-seat means. Calibration now weights seats by 2025 formal votes (summed from `CANDIDATE_CLASSIFICATION.csv`, 15,490,236 in total), and falls back to equal weights where counts are missing. At the default scenario this removes the systematic seat-primary bias against 2025 results (mean error ALP −0.22 → −0.02 pp, LNP +0.20 → −0.01 pp) and lowers mean absolute error. Central winners: default ALP 93, LNP 41, IND 13, OTH 2, GRN 1 (Casey returns to ALP, Forrest moves LNP → IND); ON 28 ON 58, ALP 56, LNP 27, IND 5, GRN 3, OTH 1 (Hughes and Gilmore to ON, Ballarat to ALP). Casey and Forrest are knife-edge seats whose remaining errors come from the category mismatch (Forrest LNP −4.6 pp with the National counted outside the Coalition); the equal-seat version reproduced them through an offsetting bias. The Phase 2 category rebuild addresses them. Figures from a local central count; the tables above predate this fix.
