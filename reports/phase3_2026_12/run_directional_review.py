"""Run the revised preference fit on the frozen federal release inputs, locally."""
import argparse
import json
from pathlib import Path
import sys
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from SRC import forecast_engine as engine
from SRC.candidate_irv import load_candidate_irv_evidence
from SRC.irv import apply_statewide_primary_adjustment, calibration_weights
from SRC.loaders import (load_baseline_primary_by_state, load_baseline_results_by_seat, load_params,
                         load_partisan_vote_index, load_preference_matrices, load_seat_metadata)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("release", type=Path)
    parser.add_argument("baseline_settings", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--workers", default=6, type=int)
    args = parser.parse_args()
    release = json.loads(args.release.read_text())
    baseline = json.loads(args.baseline_settings.read_text())
    assert baseline["targets"] == release["targets"]
    settings = baseline["settings"]
    assert settings["SIMULATIONS"] == release["draws"] == 10_000
    assert settings["SEED"] == release["seed"]
    args.output.mkdir(parents=True, exist_ok=True)

    seats = load_seat_metadata()
    matrices = load_preference_matrices()
    params = load_params()
    pvi = load_partisan_vote_index(params)
    base = load_baseline_results_by_seat()
    states = load_baseline_primary_by_state()
    evidence = load_candidate_irv_evidence()
    params = {**params, "origin_tracking": bool(settings["ORIGIN_TRACKING"]),
              "on_geography_b": settings["ON_GEOGRAPHY_B"], "_origin_trace": False}
    adjusted = apply_statewide_primary_adjustment(seats, release["targets"], pvi, params, base, states)
    central = engine.count(adjusted, matrices, params, evidence)
    central.to_csv(args.output / "central.csv", index=False)
    weights = calibration_weights(adjusted)
    columns = ["ALP_2PP", "ALP_ON_2CP"]
    forced = lambda count: dict(zip(columns, 100 * weights @ count[columns].to_numpy()))
    (args.output / "central-forced.json").write_text(json.dumps(forced(central), indent=2))
    print("Central complete", forced(central), flush=True)

    import pandas as pd
    original = engine.ordered_counts
    national_draws = []
    def observed(*args, **kwargs):
        for national, count in original(*args, **kwargs):
            national_draws.append(forced(count))
            yield national, count
    engine.ordered_counts = observed
    def progress(fraction):
        n = round(fraction * settings["SIMULATIONS"])
        if n == 1 or n % 100 == 0:
            print(f"{n}/{settings['SIMULATIONS']}", flush=True)
    result = engine.run_forecast(seats, matrices, params, pvi, base, states, evidence, release["targets"],
                                 settings, workers=args.workers, progress=progress)
    for name in ("counts", "summary", "seats", "events", "winners"):
        result[name].to_csv(args.output / f"{name}.csv", index=False)
    pd.DataFrame(national_draws).to_csv(args.output / "national-forced-draws.csv", index=False)


if __name__ == "__main__":
    main()
