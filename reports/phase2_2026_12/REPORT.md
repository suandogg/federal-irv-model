# Federal House Phase 2

## Classification and evidence

The rebuild uses the pinned Task E classification and AEC 2025 counts. All 128 official Independents and Ian Goodenough are IND. His subgroup is EX_MAJOR_PARTY. The 48 unresolved Independent assignments remain UNRESOLVED. The seven historic Liberal–National pairs retain separate candidate IDs. The script rebuilds primary, 3CP and 2CP observations by candidate and retains the existing ALP–LNP 2PP reference.

The candidate count distributes IND and OTH totals by each named candidate's observed primary share. It applies exact observed transfers when the field matches, projects eligible candidate profiles into changed fields, and otherwise uses the existing category evidence. Subgroups are retained in the candidate roster and trace. Forced-pair and forced-three comparisons continue to use the existing category calculation. The 2025 AEC tally is also retained as the historical candidate roster.

The existing preference compilers now produce 1,739 seat-flow rows across 527 seat/category/field exits, up from 1,544 rows across 488 exits. The 3,711 candidate transfers retain their ballot counts and are relabelled with the new categories. The scenario table has 111 recipient rows, with 106 retained keys, five added and four removed. See `flow_changes_by_field.csv` for each origin, surviving field, recipient, share delta and sample-size change. The shrinkage rules, IDEOLOGY, floor and Coalition-to-ON special prior were carried forward as specified.

## Central results and simulation

Vectors are ALP, LNP, GRN, ON, IND, OTH. The runs use historical default polling or audit ON 28 polling and keep the taper off. Simulations use 200 draws and seed 20261014. Scenario baselines and each incremental central count are saved under `results/`.

| Scenario | Central seats at 0ab1e1b | Central seats after Phase 2 | Phase 2 mean simulated seats |
|---|---|---|---|
| Default | 93, 41, 1, 0, 13, 2 | 93, 42, 1, 0, 12, 2 | 92.31, 42.37, 1.18, 0.06, 12.16, 1.93 |
| ON 28 | 56, 27, 3, 58, 5, 1 | 60, 25, 3, 57, 4, 1 | 61.97, 26.41, 3.28, 51.74, 5.21, 1.41 |

Against the preceding commit, category rebuild changes 6 default and 9 ON 28 winners, IND/OTH candidate counting changes 1 and 5, and separate Coalition candidates change 2 and 2. Preference recompilation and roster input change zero central winners in these scenarios. The combined changes against the starting commit are 7 default and 8 ON 28. See `winner_changes.csv` for the individual seats, `national_and_seats_by_item.csv` for turnout-weighted national primaries, and `on28_top_15.csv` for the highest ON shares.

The senior-first calibration is 80% to the other Coalition candidate with Labor alone and 55% in wider fields. The 65%/40% and 95%/70% sensitivity endpoints change no central winners, central winning margins or per-seat win probabilities across 200 matching draws in either scenario. Farrer is the only new prospective dual seat with both an eligible status and a numeric split in the supplied roster. Its central field stays single and its simulation uses the Task G probability. Farrer and New England both identify One Nation incumbency through the current holder.

## 2025 replay

With observed seat primaries, the candidate count reproduces all 150 winners, including Bullwinkel. The full builder replay remains expected-fail at the rebuilt historical national targets and `b = 1.0`. At the existing 0.5-point tolerance, 102 seats fail. OTH is the largest absolute error in all 102. The largest residuals are in Kennedy (6.30 pp) and Mayo (5.45 pp). The existing OTH strength of 0.7 compresses historical OTH geography, and national calibration then redistributes the residual across rows. The production replay also flips Bean and Goldstein to IND. The seat-by-seat errors, observed winners and projected winners are in `replay_detail.csv`.

The exact-primaries result isolates candidate counting. Bringing the full replay within tolerance would require a separate decision about the historical OTH anchor. The report preserves the existing strength assumption.
