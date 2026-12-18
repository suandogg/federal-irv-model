"""Conditional MRP geography. Never import vendor preferences or candidate decisions."""
import numpy as np


def rake(base, raw, weights):
    """Preserve the base support, row masses and weighted column totals."""
    goal = weights @ base
    mass = base.sum(axis=1, keepdims=True)
    x = np.where(base > 0, np.maximum(raw, 1e-12), 0.)
    if not np.isfinite(x).all():
        raise ValueError("Non-finite MRP geography")
    for _ in range(2000):
        total = weights @ x
        x *= np.divide(goal, total, out=np.ones_like(goal), where=total > 0)
        rows = x.sum(axis=1, keepdims=True)
        x *= np.divide(mass, rows, out=np.ones_like(rows), where=rows > 0)
        if np.max(abs(weights @ x - goal)) < 1e-10:
            return x
    raise ValueError("MRP calibration failed to converge")


def endpoint(base, raw, weights):
    """Column scales cancel on raking. Only each party's relative pattern enters."""
    means = weights @ raw
    if (means <= 0).any():
        raise ValueError("Missing primary pattern for a blended party")
    return rake(base, raw / means, weights)


def selected(value):
    parties = [s.strip() for s in value.split(",")]
    if not (2 <= len(parties) == len(set(parties)) and set(parties) <= {"ALP", "LNP", "GRN"}):
        raise ValueError("MRP_PARTIES needs two or three distinct ALP,LNP,GRN columns")
    return parties


def load_releases(path, seats):
    """Validate all vintages; retain independent vendor patterns."""
    import hashlib
    import io
    import pandas as pd
    from pathlib import Path
    from .constants import PARTIES
    data = Path(path).read_bytes()
    frame = pd.read_csv(io.BytesIO(data), dtype=str, keep_default_na=False)
    metadata = ["vendor", "release_date", "fieldwork_start", "fieldwork_end",
                "sample_size", "boundaries", "categories"]
    if frame.empty or set(frame) != set(metadata + ["division"] + PARTIES):
        raise ValueError("Invalid MRP schema or empty release")
    for col in metadata + ["division"]:
        frame[col] = frame[col].str.strip()
        if frame[col].eq("").any():
            raise ValueError("Empty MRP " + col)
    for col in metadata[1:4]:
        if not frame[col].str.fullmatch(r"\d{4}-\d{2}-\d{2}").all():
            raise ValueError("Expected ISO date in " + col)
        pd.to_datetime(frame[col], format="%Y-%m-%d", errors="raise")
    if not ((frame.fieldwork_start <= frame.fieldwork_end) &
            (frame.fieldwork_end <= frame.release_date) &
            frame.sample_size.str.fullmatch("[1-9][0-9]*")).all():
        raise ValueError("Invalid MRP fieldwork dates or sample size")
    releases = []
    for date, group in frame.groupby("release_date", sort=True):
        if len(group[metadata].drop_duplicates()) != 1:
            raise ValueError(f"Ambiguous MRP publication or inconsistent metadata on {date}")
        info = group.iloc[0][metadata].to_dict()
        if info["boundaries"] != "FED_2025":
            raise ValueError("Map old MRP boundaries before use")
        divisions = set(group.division)
        expected = set(seats.division)
        if group.division.duplicated().any() or divisions != expected:
            raise ValueError(f"Duplicate or unmatched MRP seats. Missing {expected-divisions}, extra {divisions-expected}")
        h = group.set_index("division").loc[seats.division, PARTIES].copy()
        mode = info["categories"]
        if mode not in ("six", "pooled", "no_on", "no_on_pooled"):
            raise ValueError("Unknown MRP category mapping")
        absent = mode.startswith("no_on")
        if absent != h.ON.eq("").all() or (not absent and h.ON.eq("").any()):
            raise ValueError("Unreported ON must be blank for the entire no_on release")
        if "pooled" in mode and not h.IND.eq("").all():
            raise ValueError("Pooled Other requires an empty IND column")
        if absent:
            h["ON"] = "0"
        if "pooled" in mode:
            h["IND"] = "0"
        h = h.apply(pd.to_numeric, errors="raise")
        if not h.ge(0).all().all() or not h.le(100).all().all() or (h.sum(axis=1)-100).abs().max() > 2.000001:
            raise ValueError("MRP primaries must be percentages summing to 100 ± 2 per division")
        if "pooled" in mode:
            from .loaders import load_baseline_results_by_seat
            prior = load_baseline_results_by_seat().set_index("division_key").loc[seats.division_key]
            total = prior.IND_primary + prior.OTH_primary
            fraction = (prior.IND_primary / total.where(total > 0)).fillna(0).to_numpy()
            h["IND"] = h.OTH * fraction
            h["OTH"] = h.OTH - h.IND
        if absent:
            h["ON"] = np.nan  # Unknown, never a prediction of zero.
        info["sha256"] = hashlib.sha256(data).hexdigest()
        releases.append((h, info))
    return releases

def load_release(path, seats):
    """Compatibility reader for the newest individual vintage."""
    return load_releases(path, seats)[-1]

def midpoint(start, end):
    from datetime import datetime
    a,b=(datetime.fromisoformat(x) for x in (start,end))
    return a+(b-a)/2

def contemporaneous(items, dates):
    """Latest eligible publication and every release within 30 days of its midpoint."""
    if not items:
        return []
    newest=midpoint(*dates(items[-1]))
    return [item for item in items if abs((midpoint(*dates(item))-newest).total_seconds()) <= 30*86400]


def prepare(settings, seats):
    from .loaders import RAW_DIR
    releases = load_releases(RAW_DIR / settings["MRP_SOURCE_FILE"], seats)
    releases = contemporaneous(releases, lambda x:(x[1]["fieldwork_start"],x[1]["fieldwork_end"]))
    parties = selected(settings["MRP_PARTIES"])
    info = dict(releases[-1][1], components=[r[1] for r in releases])
    arrays = [r[0][parties].to_numpy(float) for r in releases]
    raw = arrays[0] if len(arrays)==1 else np.stack(arrays)
    return (parties, raw, settings["MRP_WEIGHT"]), info


def apply_pattern(centre, config, weights, shocked=None):
    """Fit the mean change first, preserving local draw noise and locked parties."""
    parties, raw, weight = config
    base = centre[parties].to_numpy(float)
    fitted = endpoint(base, raw, weights) if raw.ndim==2 else np.mean([endpoint(base, pattern, weights) for pattern in raw], axis=0)
    change = weight * (fitted - base)
    out = (centre if shocked is None else shocked).copy()
    if shocked is None:
        out[parties] = base + change
    else:
        before = shocked[parties].to_numpy(float)
        out[parties] = rake(before, before + change, weights)
    return out
