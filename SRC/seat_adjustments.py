"""Seat-level retirement and first re-election (sophomore) adjustments.

Ported from the Victorian model's LOWER_SEAT_ADJUSTMENTS (legacy_primary_model
.apply_seat_primary_adjustments): effects are additive percentage points in the
nominated party's seat primary, every effect in a division is applied at once,
the opposite movement is shared proportionally across the other parties, and
the national calibration that follows restores the poll targets. Independents
are excluded: their personal vote is carried by ind_candidate_status.
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

from .constants import PARTIES

COLUMNS = (
    "division", "party", "retiring_incumbent", "first_re_election",
    "retirement_penalty_pp", "sophomore_bonus_pp", "manual_adjustment_pp",
    "enabled", "member", "notes",
)
ADJUSTABLE = tuple(p for p in PARTIES if p != "IND")


def _flag(value, default=False):
    text = str(value).strip().lower()
    if text in {"", "nan", "none"}:
        return default
    if text in {"1", "true", "yes", "y"}:
        return True
    if text in {"0", "false", "no", "n"}:
        return False
    raise ValueError(f"SEAT_ADJUSTMENTS flag must be true or false, not {value!r}")


def _number(value):
    text = str(value).strip()
    if text in {"", "nan", "None"}:
        return None
    number = float(text)
    if not -20 <= number <= 20:
        raise ValueError("SEAT_ADJUSTMENTS values must be within ±20 pp")
    return number


def load_seat_adjustments(path: Path, division_key) -> list[dict]:
    """Read SEAT_ADJUSTMENTS.csv. A missing file means no adjustments."""
    if not path.exists():
        return []
    frame = pd.read_csv(path, dtype=str, keep_default_na=False)
    missing = set(COLUMNS) - set(frame)
    if missing:
        raise ValueError(f"SEAT_ADJUSTMENTS missing columns: {sorted(missing)}")
    rows, seen = [], set()
    for record in frame.to_dict("records"):
        division = record["division"].strip()
        party = record["party"].strip().upper()
        if not division:
            continue
        if party not in ADJUSTABLE:
            raise ValueError(f"SEAT_ADJUSTMENTS {division}: party must be one of {ADJUSTABLE}")
        key = (division_key(division), party)
        if key in seen:
            raise ValueError(f"Duplicate SEAT_ADJUSTMENTS row: {division} {party}")
        seen.add(key)
        rows.append({
            "division": division, "division_key": key[0], "party": party,
            "retiring_incumbent": _flag(record["retiring_incumbent"]),
            "first_re_election": _flag(record["first_re_election"]),
            "retirement_penalty_pp": _number(record["retirement_penalty_pp"]),
            "sophomore_bonus_pp": _number(record["sophomore_bonus_pp"]),
            "manual_adjustment_pp": _number(record["manual_adjustment_pp"]),
            "enabled": _flag(record["enabled"], True),
            "member": record["member"].strip(), "notes": record["notes"].strip(),
        })
    return rows


def requested_pp(row: dict, retirement_penalty_pp: float, sophomore_bonus_pp: float) -> float:
    """Net requested change: −retirement + sophomore + manual. Row values override the defaults."""
    if not row["enabled"]:
        return 0.0
    retirement = (row["retirement_penalty_pp"] if row["retirement_penalty_pp"] is not None
                  else retirement_penalty_pp) if row["retiring_incumbent"] else 0.0
    sophomore = (row["sophomore_bonus_pp"] if row["sophomore_bonus_pp"] is not None
                 else sophomore_bonus_pp) if row["first_re_election"] else 0.0
    return -retirement + sophomore + (row["manual_adjustment_pp"] or 0.0)


def apply_seat_adjustments(seats: pd.DataFrame, adjustments: list[dict],
                           retirement_penalty_pp: float, sophomore_bonus_pp: float) -> pd.DataFrame:
    """Apply every division's effects at once; calibration to national targets follows in the caller."""
    if not adjustments:
        return seats
    out = seats.copy()
    positions = {key: index for index, key in out["division_key"].items()}
    requested: dict[str, dict[str, float]] = {}
    for row in adjustments:
        if row["division_key"] not in positions:
            continue
        change = requested_pp(row, retirement_penalty_pp, sophomore_bonus_pp) / 100
        if abs(change) > 1e-12:
            requested.setdefault(row["division_key"], {})[row["party"]] = change
    applied = {}
    for key, changes in requested.items():
        index = positions[key]
        current = {party: float(out.at[index, party]) for party in PARTIES}
        # A party with no vote in this seat (not contesting) is never introduced.
        changes = {party: delta for party, delta in changes.items() if current[party] > 0}
        if not changes:
            continue
        proposed = {party: max(1e-9, current[party] + changes.get(party, 0.0)) if party in changes
                    else current[party] for party in PARTIES}
        net = sum(proposed.values()) - 1.0
        balancing = [party for party in PARTIES if party not in changes and proposed[party] > 0]
        balancing_total = sum(proposed[party] for party in balancing)
        if balancing_total <= net + 1e-12:
            raise ValueError(f"Seat adjustments exceed the available vote in {key}")
        scale = (balancing_total - net) / balancing_total
        for party in balancing:
            proposed[party] *= scale
        for party in PARTIES:
            out.at[index, party] = proposed[party]
        applied[key] = {party: round(100 * delta, 6) for party, delta in changes.items()}
    out.attrs = dict(seats.attrs)
    out.attrs["seat_adjustments_requested_pp"] = applied
    return out
