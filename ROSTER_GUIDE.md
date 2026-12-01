# Maintaining ROSTER_2028

Use the columns in `data/raw/ROSTER_2028.csv` as the tab header, with one row per active division. The committed CSV is the fallback. Every prefilled row needs owner review. Record the latest announcement or nomination source and its date, and clear the review flag when checked.

- `current_holder_party` uses ALP, LNP, GRN, ON, IND or OTH. Enter the current member separately. Record changes since 2025 as yes, no or unknown, with a note. Farrer and New England are ON-held. The holder records incumbency and does not add a new numerical bonus.
- Set `retiring` to yes, no or unknown. Update the status and probability when a retirement changes contest prospects. The engine uses the supplied status, rather than inferring nominations from a retirement.
- Set `second_coalition_status` to confirmed, likely, possible or none. `second_coalition_party` accepts LP or NP. For a new contest with a single historical Liberal or National, blank infers the other party. Queensland and NT use merged affiliates.
- `national_fraction` is the National share of the combined Coalition primary. A roster value takes precedence. Without one, a historical pair uses its 2025 split. A new pair uses the mean historical split for its state, 0.44 in NSW, or the national mean when a state has no pairs. New pairs using this fallback show “default split” in the count trace.
- All prospective runs follow roster status, including historical pairs. WA's four repeats are confirmed. Bendigo is possible at 3.91%. Barker and Grey are possible using Task G’s 17.86% conditional open-seat rates because Task G assigns zero under the incumbent-held rule. Review those conditional estimates when retirement information is available.
- Central runs include confirmed and likely pairs. Simulations draw likely and possible pairs once per seat per replicate, using `second_coalition_probability` or the built-in 0.75 and 0.25 fallbacks. For a historical pair that does not activate, its 2025 senior candidate carries the Coalition total. Zero-SD runs use the central field. The historical replay uses the actual 2025 field.
- `ind_candidate_status_override` accepts INCUMBENT, ESTABLISHED, NEW, NONE or blank to inherit. `one_nation_contests` accepts yes, no or blank to inherit. A new IND pile without a 2025 roster is a category-level stand-in until a candidate roster exists.

The live refresh reads this tab under the existing read-only scope. Release snapshots use reviewed inputs committed to the federal repository.
