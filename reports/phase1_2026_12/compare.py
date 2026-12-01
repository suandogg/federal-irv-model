"""Compare committed Phase 1 increments using isolated input snapshots."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from pathlib import Path
import os
import subprocess
import sys
import tarfile
from tempfile import TemporaryDirectory

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
SCENARIOS = {
    "default": [34.56, 31.82, 12.20, 6.40, 7.27, 7.75],
    "on28": [27, 21, 13, 28, 5.5, 5.5],
}
PARTIES = ["ALP", "LNP", "GRN", "ON", "IND", "OTH"]


def worker(folder, draws, b, only):
    from SRC.candidate_irv import load_candidate_irv_evidence
    from SRC.forecast_engine import count, run_forecast
    from SRC.forecast_params import load_forecast_params
    from SRC.irv import apply_statewide_primary_adjustment
    from SRC.loaders import (
        load_baseline_primary_by_state, load_baseline_results_by_seat, load_params,
        load_partisan_vote_index, load_preference_matrices, load_seat_metadata,
    )
    from SRC.senate_scenario import project_chamber

    params = load_params()
    if b is not None:
        params["on_geography_b"] = b
    inputs = (
        load_seat_metadata(), load_preference_matrices(), params, load_partisan_vote_index(params),
        load_baseline_results_by_seat(), load_baseline_primary_by_state(), load_candidate_irv_evidence(),
    )
    for scenario, targets in SCENARIOS.items():
        if only and scenario != only:
            continue
        targets = dict(zip(PARTIES, targets))
        seats, matrices, params, pvi, baseline, national, evidence = inputs
        adjusted = apply_statewide_primary_adjustment(seats, targets, pvi, params, baseline, national)
        actual = count(adjusted, matrices, params, evidence)
        key = "division_key"
        house = actual[[key, "winner", "runner_up", "winner_pct", "ALP_2PP"]].merge(
            adjusted[[key, *PARTIES]], on=key, validate="one_to_one",
        )
        house.to_csv(folder / f"{scenario}_central.csv", index=False)
        if draws:
            settings, _ = load_forecast_params()
            settings["SIMULATIONS"] = draws
            if b is not None:
                settings["ON_GEOGRAPHY_B"] = b
            forecast = run_forecast(*inputs, targets, settings)
            forecast["summary"].to_csv(folder / f"{scenario}_simulation_summary.csv", index=False)
            forecast["seats"].to_csv(folder / f"{scenario}_simulation_seats.csv", index=False)
            senate = project_chamber(targets)
            pd.DataFrame([senate["chamber_seats"]]).to_csv(folder / f"{scenario}_senate.csv", index=False)
            pd.DataFrame([
                {"state": state["state"], "party": party, "target_pct": share}
                for state in senate["states"] for party,share in state.get("dropped_primary_targets", {}).items()
            ], columns=["state", "party", "target_pct"]).to_csv(folder / f"{scenario}_senate_dropped.csv", index=False)


def snapshot(name, commit, draws, b=None, only=None):
    folder = OUT / "results" / name
    folder.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory() as temporary:
        code = subprocess.check_output(["git", "-C", ROOT, "archive", commit, "SRC", "data"])
        with tarfile.open(fileobj=BytesIO(code)) as archive:
            archive.extractall(temporary, filter="data")
        env = dict(os.environ, PYTHONPATH=os.pathsep.join([temporary, os.environ.get("PYTHONPATH", "")]))
        command = [sys.executable, str(__file__), "--worker", str(folder), "--draws", str(draws)]
        if b is not None:
            command += ["--b", str(b)]
        if only:
            command += ["--only", only]
        subprocess.run(command, cwd=temporary, env=env, check=True)


def compare(draws, head):
    commits = subprocess.check_output(
        ["git", "-C", ROOT, "rev-list", "--reverse", f"bf677d1..{head}"], text=True,
    ).split()
    if len(commits) == 8:
        commits.pop()  # The eighth commit records these checks and preserves the archive path.
    if len(commits) != 7:
        raise ValueError("Select the Phase 1 fix series with --head")
    commits = ["bf677d1", *commits]
    with ThreadPoolExecutor(max_workers=4) as pool:
        jobs = [pool.submit(snapshot,str(i),c,draws if i in {0,7} else 0) for i,c in enumerate(commits)]
        jobs.append(pool.submit(snapshot,"b09",commits[-1],draws,.9,"on28"))
        for job in jobs:
            job.result()
    summaries, changes = [], []
    for scenario in SCENARIOS:
        previous = original = None
        for i,commit in enumerate(commits):
            run = pd.read_csv(OUT / "results" / str(i) / f"{scenario}_central.csv").set_index("division_key")
            if original is None:
                original = run
            row = {"scenario": scenario, "item": i, "commit": commit,
                   "winner_changes_vs_baseline": int(run.winner.ne(original.winner).sum())}
            row.update({f"{p}_primary_pct": run[p].mean()*100 for p in PARTIES})
            row.update({f"{p}_seats": int(run.winner.eq(p).sum()) for p in PARTIES})
            if previous is not None:
                different = run.winner.ne(previous.winner)
                row["winner_changes_vs_previous"] = int(different.sum())
                for seat in run.index[different]:
                    changes.append([scenario, i, seat, previous.at[seat,"winner"], run.at[seat,"winner"]])
            previous = run
            summaries.append(row)
        for seat in run.index[run.winner.ne(original.winner)]:
            changes.append([scenario, "combined", seat, original.at[seat,"winner"], run.at[seat,"winner"]])
    pd.DataFrame(summaries).to_csv(OUT / "national_and_seats_by_item.csv", index=False)
    pd.DataFrame(changes, columns=["scenario","item","seat","before","after"]).to_csv(OUT / "winner_changes.csv", index=False)
    top = pd.read_csv(OUT / "results/7/on28_central.csv").nlargest(15, "ON")
    top[["division_key", "ON", "winner"]].to_csv(OUT / "on28_top_15.csv", index=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--draws", type=int, default=200)
    parser.add_argument("--head", default="HEAD")
    parser.add_argument("--worker", type=Path)
    parser.add_argument("--b", type=float)
    parser.add_argument("--only")
    args = parser.parse_args()
    if args.worker:
        worker(args.worker,args.draws,args.b,args.only)
    else:
        compare(args.draws,args.head)
