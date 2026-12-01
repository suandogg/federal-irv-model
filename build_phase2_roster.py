"""Prefill the owner-review roster from the pinned Task G table and 2025 winners."""
from pathlib import Path
import pandas as pd
from SRC.roster import COLUMNS

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
task = pd.read_csv(DATA / "phase2/task_g_2028.csv")
candidates = pd.read_csv(DATA / "raw/CANDIDATE_CLASSIFICATION.csv")
winners = candidates[candidates.Elected.eq("Y")].set_index("Electorate").CandidateName
juniors = candidates[candidates.CoalitionContestRole.eq("junior")].set_index("Electorate").OfficialPartyCode
override = {
    "Farrer": ("David Farley", "One Nation won the 2026 by-election; Liberal won in 2025.",
               "https://results.aec.gov.au/31633/Website/HouseDivisionPage-31633-118.htm"),
    "New England": ("Barnaby Joyce", "Won for the Nationals in 2025 and subsequently joined One Nation.",
                    "https://www.aph.gov.au/Senators_and_Members/Parliamentarian?MPID=e5d"),
}
party_map = {"LP": "LNP", "NP": "LNP", "LNP": "LNP", "CLP": "LNP"}
out = []
for row in task.itertuples():
    division = row.DivisionNm
    holder = party_map.get(row.holder_2026, row.holder_2026)
    member = winners[division]
    note = ""
    source = "Task G election-history roster"
    if division in override:
        member, note, source = override[division]
    party = juniors.get(division, {"Farrer": "NP", "New England": "LP"}.get(division, ""))
    status, probability = row.status, row.p_2028
    if row.dual and row.StateAb == "WA":
        status, probability = "confirmed", 1.0
    elif row.dual:
        probability = row.p_2028 or row.p_if_coalition_retires
        status = "likely" if probability >= .5 else "possible"
    out.append(dict(division=division, current_holder_party=holder if holder in {"ALP","LNP","GRN","ON","IND"} else "OTH",
                    current_member=member, holder_change_since_2025="yes" if note else "unknown",
                    holder_change_note=note, retiring="yes" if pd.notna(row.retirement) else "unknown",
                    second_coalition_status=status, second_coalition_party=party,
                    national_fraction=row.suggested_nat_fraction_if_new,
                    ind_candidate_status_override="", one_nation_contests="yes" if division in override else "",
                    source=source, date="2026-12-01", review="owner review",
                    second_coalition_probability=probability))
pd.DataFrame(out, columns=COLUMNS).to_csv(DATA / "raw/ROSTER_2028.csv", index=False)
