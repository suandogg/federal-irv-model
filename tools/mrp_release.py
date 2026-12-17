"""Convert and validate federal MRP seat primaries. Never infer a boundary match."""
import argparse
import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
import pandas as pd
from SRC.constants import PARTIES
from SRC.loaders import RAW_DIR, load_seat_metadata
from SRC.mrp import load_release

STANDARD = RAW_DIR / "MRP_SEAT_PRIMARIES.csv"
LABELS = {"division": "division", "electorate": "division", "labor": "ALP",
          "coalition": "LNP", "greens": "GRN", "one nation": "ON",
          "independent": "IND", "independents": "IND", "other": "OTH", "others": "OTH",
          **{k.lower():k for k in PARTIES}}


def name(value):
    return str(value).strip().replace("’", "'")


def remap(source, path, divisions):
    """Crosswalk weights are fractions of the new seat contributed by old seats."""
    mapping = pd.read_csv(path, keep_default_na=False)
    if set(mapping) != {"old", "new", "weight"}:
        raise ValueError("Crosswalk needs old,new,weight")
    for key in ("old","new"):
        mapping[key] = mapping[key].map(name)
    if (set(mapping.old) != set(source.index) or set(mapping.new) != set(divisions)
            or mapping.duplicated(["old","new"]).any() or not mapping.weight.gt(0).all()
            or not np.allclose(mapping.groupby("new").weight.sum(), 1, rtol=0, atol=1e-7)):
        raise ValueError("Incomplete crosswalk or invalid target-seat weights")
    merged = mapping.join(source, on="old", validate="many_to_one")
    return merged[source.columns].mul(merged.weight, axis=0).groupby(merged.new).sum()


def convert(args, seats):
    source = pd.read_csv(args.input, keep_default_na=False)
    if "division_rb" in source:
        # The December comparison also contains PRISM columns, winners and probabilities.
        source = source[["division_rb"]+[p+"_rb" for p in PARTIES]]
        source.columns = ["division"]+PARTIES
    else:
        source = source.rename(columns=lambda k: LABELS.get(k.strip().lower(), k))
    if not source.columns.is_unique or "division" not in source:
        raise ValueError("Need one division field and unique primary categories")
    source["division"] = source.division.map(name)
    source = source.set_index("division")
    if not source.index.is_unique:
        raise ValueError("Duplicate source division")
    cols = [k for k in PARTIES if k in source]
    if not {"ALP","LNP","GRN","OTH"} <= set(cols) or source.index.isin([""]).any():
        raise ValueError("Missing division or mandatory primary category")
    if args.boundaries != "FED_2025" and not args.crosswalk:
        raise ValueError("Old boundaries require --crosswalk")
    values = source[cols].apply(pd.to_numeric, errors="raise")
    if (not values.ge(0).all().all() or not values.le(100).all().all()
            or (values.sum(axis=1)-100).abs().max() > 2.000001):
        raise ValueError("Invalid source percentages or row sums")
    if args.crosswalk:
        values = remap(values, args.crosswalk, seats.division)
    else:
        canonical = {s.casefold(): s for s in seats.division}
        canonical["grey"] = "O'Donoghue"
        values.index = values.index.map(lambda s: canonical.get(s.casefold(), s))
    mode = ("six" if "IND" in cols else "pooled") if "ON" in cols else (
        "no_on" if "IND" in cols else "no_on_pooled")
    # Missing ON stays missing. Missing IND indicates a pooled residual.
    result = values.reindex(columns=PARTIES).rename_axis("division").reset_index()
    result = result.assign(vendor=args.vendor, release_date=args.release,
                           fieldwork_start=args.start, fieldwork_end=args.end,
                           sample_size=args.sample, boundaries="FED_2025", categories=mode)
    result = result[list(result.columns[7:])+list(result.columns[:7])]
    if args.append_to:
        previous = pd.read_csv(args.append_to, dtype=str, keep_default_na=False)
        load_release(args.append_to, seats)
        if args.release <= previous.release_date.max():
            raise ValueError("Appended release must be newer than the current file")
        result = pd.concat([previous, result], ignore_index=True)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    check = sub.add_parser("validate")
    check.add_argument("file", type=Path, nargs="?", default=STANDARD)
    new = sub.add_parser("convert")
    new.add_argument("input", type=Path)
    new.add_argument("file", type=Path)
    for option in ("vendor", "release", "start", "end", "sample", "boundaries"):
        new.add_argument("--"+option, required=True)
    new.add_argument("--crosswalk", type=Path)
    new.add_argument("--append-to", type=Path)
    args = parser.parse_args()
    seats = load_seat_metadata()
    if args.action == "convert":
        from tempfile import TemporaryDirectory
        result = convert(args, seats)
        with TemporaryDirectory() as folder:
            trial = Path(folder)/"trial.csv"
            result.to_csv(trial, index=False, lineterminator="\n")
            load_release(trial, seats)
            with args.file.open("xb") as out:
                out.write(trial.read_bytes())
    frame, info = load_release(args.file, seats)
    print(json.dumps(dict(info, divisions=len(frame)), indent=2))


if __name__ == "__main__":
    main()
