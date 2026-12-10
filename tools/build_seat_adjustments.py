"""Build data/raw/SEAT_ADJUSTMENTS.csv (retirement and first re-election flags).

Rules (10 December 2026, following the Victorian LOWER_SEAT_ADJUSTMENTS file):
- First re-election: a 2025 winner who was not the sitting member (AEC HistoricElected = N)
  and had never been elected to the House before, plus by-election winners since 2025.
  Same-party successors count, as in Victoria (e.g. Albert Park 2022).
- Retirement: the roster's `retiring = yes`, applied to the holder's party; and the party
  that held the seat at the 2025 election when its member has since left it (by-election
  or defection), as in Victoria's Prahran row.
- Independents are excluded (ind_candidate_status carries their personal vote).
Sizes are left blank so the model defaults (1 pp each) apply.

The SEAT_ADJUSTMENTS tab of the federal testing workbook is the editable source (synced like
ROSTER_2028). This script seeded it on 10 Dec 2026. Rerunning it overwrites the CSV, so copy any
owner edits from the tab first, or edit the tab and let the app refresh the CSV.

Usage: python tools/build_seat_adjustments.py
"""
import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
COLUMNS = ("division", "party", "retiring_incumbent", "first_re_election", "retirement_penalty_pp",
           "sophomore_bonus_pp", "manual_adjustment_pp", "enabled", "member", "notes")
# 2025 winners who had been House members before (checked against AEC 2007–2022 winners).
FORMER_MEMBERS = {"Goldstein": "Tim Wilson was the member for Goldstein 2016–2022; not a first re-election."}
# Changes since the 2025 election, from ROSTER_2028 holder_change notes.
SINCE_2025 = {
    "Farrer": {"retiring": ("LNP", "Sussan Ley (Liberal) resigned; by-election 9 May 2026."),
               "sophomore": ("ON", "David Farley", "Won the 9 May 2026 by-election; first general-election defence.")},
    "New England": {"retiring": ("LNP", "Barnaby Joyce left the Nationals and joined One Nation (Dec 2025); the Coalition loses its sitting member. His personal vote moving to One Nation is not modelled.")},
}


def main():
    roster = {row["division"]: row for row in csv.DictReader(open(RAW / "ROSTER_2028.csv"))}
    rows = {}

    def add(division, party, **fields):
        row = rows.setdefault((division, party), {c: "" for c in COLUMNS} | {
            "division": division, "party": party, "retiring_incumbent": "FALSE",
            "first_re_election": "FALSE", "enabled": "TRUE"})
        row.update(fields)

    for record in csv.DictReader(open(RAW / "CANDIDATE_CLASSIFICATION.csv")):
        if record["Election"] != "2025" or record["Elected"] != "Y" or record["HistoricElected"] != "N":
            continue
        division, party = record["Electorate"], record["ModelCategory"]
        if party == "IND" or division in FORMER_MEMBERS or division in SINCE_2025:
            continue
        if roster.get(division, {}).get("holder_change_since_2025") == "yes":
            continue
        add(division, party, first_re_election="TRUE", member=record["CandidateName"],
            notes="First elected 2025.")
    for division, change in SINCE_2025.items():
        party, note = change["retiring"]
        add(division, party, retiring_incumbent="TRUE", notes=note)
        if "sophomore" in change:
            party, member, note = change["sophomore"]
            add(division, party, first_re_election="TRUE", member=member, notes=note)
    for division, record in roster.items():
        if record["retiring"] == "yes":
            party = record["current_holder_party"]
            if party == "IND":
                continue
            add(division, party, retiring_incumbent="TRUE", member=record["current_member"],
                notes="Retiring (ROSTER_2028 retiring = yes).")
    with open(RAW / "SEAT_ADJUSTMENTS.csv", "w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=COLUMNS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(sorted(rows.values(), key=lambda row: (row["division"], row["party"])))
    print(f"Wrote {len(rows)} rows")


if __name__ == "__main__":
    main()
