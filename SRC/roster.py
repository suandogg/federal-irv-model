"""Read and validate the prospective House roster."""
import pandas as pd

COLUMNS = (
    "division", "current_holder_party", "current_member", "holder_change_since_2025",
    "holder_change_note", "retiring", "second_coalition_status", "second_coalition_party",
    "national_fraction", "ind_candidate_status_override", "one_nation_contests",
    "source", "date", "review", "second_coalition_probability",
)


def load_roster(path):
    if not path.exists():
        return pd.DataFrame(columns=COLUMNS)
    roster = pd.read_csv(path, dtype=str, keep_default_na=False)
    missing = set(COLUMNS) - set(roster)
    if missing:
        raise ValueError(f"Missing ROSTER_2028 columns: {sorted(missing)}")
    roster = roster.loc[:, list(COLUMNS)].apply(lambda col: col.str.strip())
    roster = roster[roster.division.ne("")].copy()
    if roster.division.str.upper().duplicated().any():
        raise ValueError("Duplicate division in ROSTER_2028")
    enums = {
        "current_holder_party": {"", "ALP", "LNP", "GRN", "ON", "IND", "OTH"},
        "holder_change_since_2025": {"", "yes", "no", "unknown"},
        "retiring": {"", "yes", "no", "unknown"},
        "second_coalition_status": {"", "confirmed", "likely", "possible", "none"},
        "second_coalition_party": {"", "LP", "NP"},
        "ind_candidate_status_override": {"", "INCUMBENT", "ESTABLISHED", "NEW", "NONE"},
        "one_nation_contests": {"", "yes", "no"},
    }
    for column, values in enums.items():
        if not roster[column].isin(values).all():
            raise ValueError(f"Invalid ROSTER_2028 value in {column}")
    for column in ("national_fraction", "second_coalition_probability"):
        raw = roster[column]
        numeric = pd.to_numeric(raw, errors="coerce")
        if (raw.ne("") & ~numeric.between(0, 1)).any():
            raise ValueError(f"ROSTER_2028 {column} must be a fraction between zero and one")
        roster[column] = numeric
    if (roster.national_fraction.notna() & ~roster.national_fraction.between(0, 1, inclusive="neither")).any():
        raise ValueError("A dual contest requires positive Liberal and National fractions")
    implied = roster.second_coalition_status.map({"confirmed": 1.0, "likely": .75, "possible": .25, "none": 0.0})
    roster["second_coalition_probability"] = roster.second_coalition_probability.fillna(implied).fillna(0)
    return roster
