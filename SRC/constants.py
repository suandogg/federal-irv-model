PARTIES = ["ALP", "LNP", "GRN", "ON", "IND", "OTH"]

PARTY_LABELS = {
    "ALP": "Australian Labor Party",
    "LNP": "Liberal-National Coalition",
    "GRN": "Australian Greens",
    "ON": "One Nation",
    "IND": "Independents",
    "OTH": "Other",
}

PARTY_COLOURS = {
    "ALP": {"bg": "#ff0000", "text": "white"},
    "LNP": {"bg": "#4285f4", "text": "white"},
    "GRN": {"bg": "#34a853", "text": "white"},
    "ON": {"bg": "#ff6d01", "text": "white"},
    "IND": {"bg": "#46bdc6", "text": "white"},
    "OTH": {"bg": "#9900ff", "text": "white"},
}

STATE_ORDER = ["NSW", "VIC", "QLD", "WA", "SA", "TAS", "ACT", "NT"]

DEFAULT_ON_GEOGRAPHY_B = 0.9
# Geography defaults approved 9 December 2026 (two-of-three-elections rule; see SRC/geography_trials.py).
DEFAULT_ON_SENATE_ADJUST = True
DEFAULT_GRN_PVI_PERSISTENCE = 0.88
