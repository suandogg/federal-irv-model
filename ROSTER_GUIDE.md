# Maintaining ROSTER_2028

Use the columns in `data/raw/ROSTER_2028.csv` as the tab header, with one row per active division. The committed CSV is the fallback. Every prefilled row needs owner review. Record the latest announcement or nomination source and its date, and clear the review flag when checked.

- `current_holder_party` uses ALP, LNP, GRN, ON, IND or OTH. Enter the current member separately. Record changes since 2025 as yes, no or unknown, with a note. Farrer and New England are ON-held. The holder records incumbency and does not add a new numerical bonus.
- Set `retiring` to yes, no or unknown. Update the status and probability when a retirement changes contest prospects. The engine uses the supplied status, rather than inferring nominations from a retirement.
- Set `second_coalition_status` to confirmed, likely, possible or none and `second_coalition_party` to LP or NP. Enter `national_fraction` as the National share of the combined Coalition primary, e.g. 0.44. New contests require the party and a split. Without a supplied split they stay single. Historical dual contests retain the 2025 split unless an active override supplies one.
- Central runs include confirmed and likely new contests with a valid split. Simulations draw likely and possible contests once per seat per replicate, using `second_coalition_probability` or the built-in 0.75 and 0.25 fallbacks. Confirmed contests are fixed. Zero-SD runs use the central field.
- `ind_candidate_status_override` accepts INCUMBENT, ESTABLISHED, NEW, NONE or blank to inherit. `one_nation_contests` accepts yes, no or blank to inherit. A new IND pile without a 2025 roster is a category-level stand-in until a candidate roster exists.

The live refresh reads this tab under the existing read-only scope. Release snapshots use reviewed inputs committed to the federal repository.
