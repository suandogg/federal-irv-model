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
DEFAULT_GRN_PVI_PERSISTENCE = 0.90
# Seat candidate effects (10 December 2026), ported from the Victorian model's
# LOWER_SEAT_ADJUSTMENTS defaults; not refitted for federal elections.
DEFAULT_RETIREMENT_PENALTY_PP = 1.0
DEFAULT_SOPHOMORE_BONUS_PP = 1.0
# Labor low-baseline taper on by default (owner approval, 11 December 2026): Victoria 2026 and the
# federal AEC 2007-2025 backtest support it, SA 2026 does not (two of three). Since 13 December 2026 the
# swing taper applies only in a Labor fall (OTM-017; the backtest is slightly worse in Labor gains).
DEFAULT_ALP_LOW_BASE_TAPER = True
