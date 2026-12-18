# Federal primary geography release log

Each row identifies the active release at that point. The Git snapshot and digest refer to the standard input. A release is eligible only from publication. Weight is a separate decision.

| Added | Vendor | Publication | Fieldwork | Sample | Seats | Mapping and source | Standard CSV SHA256 | Review |
|---|---|---|---|---:|---:|---|---|---|
| 2026-12-17 | Accent/RedBridge | 2026-12-16 | 2026-11-16 to 2026-12-03 | 4,461 | 150 | [Table 5](https://www.accent-research.com/projects/afr-redbridge-group-and-accent-research-federal-vote-intention-mrp), six columns from otm-docs/reference/redbridge_compare_2026-12-16/prism_vs_redbridge_seats.csv. FED_2025 with current names. | d3ae39919e87ccac8b716f7e6c641f997b5750ea5560eb2708a3facb2748272e | OTM-027. 25% comparison in otm-docs/reference/mrp_interim_2026-12-17/december. Default 0. |
| 2026-12-17 | DemosAU | 2025-12-01 | 2025-10-05 to 2025-11-11 | 6,928 | 150 | Report PDF "DemosAU Oct/Nov Federal MRP Report" (seat primary table, text). Pooled IND+OTH. Grey named O'Donoghue. | 715832bd92bbc32689eb9fb794fd6f114bc12f9d6b5b4822257515a63b931639 | Backcasts only (as-of rule). |
| 2026-12-17 | DemosAU | 2026-03-20 | 2026-01-13 to 2026-03-03 | 8,484 | 150 | "DemosAU MRP Seat Projections Feb/March 2026" PDF. Tables are images: shares measured from bar widths, checked against printed labels. Pooled. | f1aa29c990c9acd5293d60689c5724a7c5b253ecc538d06738db872995e01293 | Backcasts only. |
| 2026-12-17 | Accent/RedBridge | 2026-05-22 | 2026-04-29 to 2026-05-14 | 6,015 | 150 | AFR/RedBridge/Accent May 2026 PDF, Table 6 point estimates (six columns). Publication taken as the PDF date. | 50bf88c6912cc2245f6689f8c53d4b6766ebc5a145db36bf4e5eed8ec43d6161 | Backcasts only. |
| 2026-12-17 | DemosAU | 2026-07-27 | 2026-05-27 to 2026-07-11 | 9,343 | 150 | demosau.com "New MRP model points to hung parliament" (posted 26 Jul UTC); Flourish 29779208 primary table. Pooled. | 0cb022cd51f924a5337db17e17e626e7294372d1a35e5108f066686e1af6adef | Backcasts only. |
| 2026-12-17 | DemosAU | 2026-10-12 | 2026-08-04 to 2026-09-19 | 9,740 | 150 | demosau.com "New mega-poll shows One Nation losing ground" (posted 11 Oct UTC); Flourish 30532149 primary table. Pooled. | c55387f81cd91e7112755db3270297414b4001b5c2bc3f921aaa66177bd08f94 | Backcasts only. |

17 Dec 2026: release weight set to 0.25 in the live FORECAST PARAMS Sheet and the committed CSV (OTM-027, Callum's approval). The 16 Dec release was originally MRP_SEAT_PRIMARIES.csv; preserved byte for byte as MRP_REDBRIDGE_2026-12-16.csv on 19 Dec. The schedule for backcasts is in tools/federal_runs.py.

| Added | Vendor | Publication | Fieldwork | Sample | Seats | Mapping and source | Standard CSV SHA256 | Review |
|---|---|---|---|---:|---:|---|---|---|
| 2026-12-19 | Accent/RedBridge | 2026-12-16 | 2026-11-16 to 2026-12-03 | 4,461 | 150 | Preserved exact single release `MRP_REDBRIDGE_2026-12-16.csv` | d3ae39919e87ccac8b716f7e6c641f997b5750ea5560eb2708a3facb2748272e | OTM-033 constituent |
| 2026-12-19 | DemosAU | 2026-12-18 | 2026-10-13 to 2026-12-02 | 7,874 | 150 | [Published post](https://demosau.com/news/latest-demosau-mega-poll-shows-labor-would-lose-government-if-election-held-today/), [HTML seat table](https://demosau.com/wp-content/uploads/DemosAU/National-MRP-Q4-2026.html); embedded JSON is table's printed label source; all 150 totals exactly 100; pooled IND+OTH, Grey→O'Donoghue. `MRP_DEMOSAU_2026-12-18.csv` | 702593bf06d9eca2e08b95e70a4e0c127e5a9ed537022da467d21c89798f439b | OTM-033 constituent |
| 2026-12-19 | Equal fitted patterns | 2026-12-18 | Midpoints 17.5 days apart | — | 150×2 | `MRP_SEAT_PRIMARIES.csv` holds both intact release blocks; fit each pattern separately to current PRISM margins, then average inside 25%; no raw averaging or ON/IND/OTH change. | b18e9b5d73735102dbc1f842797f8d2f51f9cf616b6465cc960f1dacb9aa541b | OTM-033 discretionary; as-of schedule unaffected at all 18 backcast dates. |
