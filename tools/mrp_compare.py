"""Compare two weights against identical national and local draws, offline."""
import argparse
import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
import pandas as pd
from SRC.constants import PARTIES
from SRC.forecast_engine import run_forecast
from SRC.forecast_params import load_forecast_params
from SRC.loaders import (load_seat_metadata, load_preference_matrices, load_params,
                         load_partisan_vote_index, load_baseline_results_by_seat,
                         load_baseline_primary_by_state)
from SRC.candidate_irv import load_candidate_irv_evidence
from SRC.irv import calibration_weights


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--targets", type=float, nargs=6, required=True, help="ALP LNP GRN ON IND OTH, percent")
    parser.add_argument("--weight", type=float, default=.25)
    parser.add_argument("--source", help="CSV filename in data/raw")
    parser.add_argument("--draws", type=int, default=1000)
    parser.add_argument("--workers", type=int, default=3)
    args = parser.parse_args()
    if min(args.targets) < 0 or not np.isclose(sum(args.targets), 100):
        parser.error("Targets must sum to 100")
    out = args.output
    out.mkdir(exist_ok=False, parents=True)
    settings = load_forecast_params()[0]
    if args.source:
        settings["MRP_SOURCE_FILE"] = args.source
    seats, params = load_seat_metadata(), load_params()
    inputs = (seats, load_preference_matrices(), params, load_partisan_vote_index(params),
              load_baseline_results_by_seat(), load_baseline_primary_by_state(),
              load_candidate_irv_evidence(), dict(zip(PARTIES, args.targets)))
    weights = calibration_weights(seats)
    summary = []
    calls = seats[["division"]].copy()
    for arm, weight in [("control", 0.), ("blend", args.weight)]:
        draws = []
        def capture(result):
            draws.append(result[[p+"_primary" for p in PARTIES]].to_numpy())
            if len(draws) % 100 == 0:
                print(arm, len(draws), flush=True)
        result = run_forecast(*inputs, dict(settings, SIMULATIONS=args.draws, MRP_WEIGHT=weight),
                              workers=args.workers, observe_count=capture, restore_turnout=True)
        data = np.stack(draws)
        targets = result["primaries"].to_numpy()
        counts = result["counts"]
        error = abs(100*(weights @ data) - targets).max()
        print("Max primary residual pp", error, flush=True)
        np.testing.assert_allclose(data.sum(axis=2), 1, atol=1e-7)
        assert error < 1e-5
        locked = [i for i,p in enumerate(PARTIES) if p not in settings["MRP_PARTIES"].split(",")]
        if arm == "control":
            original, national, baseline = data, targets, counts
        else:
            np.testing.assert_array_equal(national, targets)
            np.testing.assert_allclose(original[:,:,locked], data[:,:,locked], atol=1e-10, rtol=0)
        counts.to_csv(out/f"{arm}_counts.csv", index=False)
        manifest = result["manifest"]
        audit = {k:manifest[k] for k in ("fingerprint","settings","targets","mrp_release","restore_turnout")}
        audit["max_error_pp"] = float(error)
        (out/f"{arm}.json").write_text(json.dumps(audit,indent=2)+"\n")
        prob = result["seats"][[p+" win %" for p in PARTIES]].copy()
        prob.columns = PARTIES
        calls[arm] = prob.idxmax(axis=1).mask(prob.eq(prob.max(axis=1),axis=0).sum(axis=1)>1,"tie")
        calls[arm+"_pct"] = prob.max(axis=1)
        for party in PARTIES:
            calls[arm+"_"+party] = prob[party]
            c = counts[party]
            delta = c-baseline[party]
            summary.append(dict(arm=arm,party=party,mean=c.mean(),low=c.quantile(.05,interpolation="nearest"),
                                high=c.quantile(.95,interpolation="nearest"),median=c.median(),
                                change=delta.mean(),paired_mcse=delta.sem()))
    table = pd.DataFrame(summary)
    table.to_csv(out/"expected.csv",index=False)
    calls.to_csv(out/"probabilities.csv",index=False)
    changes = calls[calls.control != calls.blend]
    changes.to_csv(out/"changes.csv",index=False)
    print(table.to_string(index=False))
    print(changes[["division","control","control_pct","blend","blend_pct"]].to_string(index=False))


if __name__ == "__main__":
    main()
