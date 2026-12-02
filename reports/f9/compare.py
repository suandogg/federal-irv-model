"""Compare corrected holder and parcel runs using isolated input snapshots."""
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


def worker(folder, draws, offset, origin_tracking):
    from time import perf_counter
    from SRC.candidate_irv import load_candidate_irv_evidence, run_candidate_irv_all
    from SRC.forecast_engine import run_forecast
    from SRC.forecast_params import load_forecast_params
    from SRC.irv import apply_statewide_primary_adjustment
    from SRC.loaders import (
        load_baseline_primary_by_state, load_baseline_results_by_seat, load_params,
        load_partisan_vote_index, load_preference_matrices, load_seat_metadata,
    )


    params = load_params()
    params["_coalition_on_offset"] = offset
    params["origin_tracking"] = origin_tracking
    inputs = (
        load_seat_metadata(), load_preference_matrices(), params, load_partisan_vote_index(params),
        load_baseline_results_by_seat(), load_baseline_primary_by_state(), load_candidate_irv_evidence(),
    )
    for scenario, targets in SCENARIOS.items():
        targets = dict(zip(PARTIES, targets))
        seats, matrices, params, pvi, baseline, national, evidence = inputs
        adjusted = apply_statewide_primary_adjustment(seats, targets, pvi, params, baseline, national)
        actual, trace = run_candidate_irv_all(adjusted, matrices, params, evidence)
        key = "division_key"
        house = actual[[key, "winner", "runner_up", "winner_pct", "ALP_2PP"]].merge(
            adjusted[[key, *PARTIES]], on=key, validate="one_to_one",
        )
        house["LNP_before_leakage"] = house.LNP
        for party in PARTIES:
            if f"{party}_primary" in actual:
                house[party] = house[key].map(actual.set_index(key)[f"{party}_primary"])
        house.to_csv(folder / f"{scenario}_central.csv", index=False)
        trace.groupby(["basis", "eliminated"]).transfer.agg(
            rounds="size", transferred_share="sum"
        ).reset_index().to_csv(folder / f"{scenario}_provenance.csv", index=False)
        trace.to_csv(folder / f"{scenario}_rounds.csv", index=False)
        if draws:
            settings, _ = load_forecast_params()
            settings["SIMULATIONS"] = draws
            settings["SEED"] = 20261014
            settings["ORIGIN_TRACKING"] = origin_tracking
            started = perf_counter()
            forecast = run_forecast(*inputs, targets, settings)
            (folder / f"{scenario}_runtime_seconds.txt").write_text(f"{perf_counter()-started:.3f}\n")
            forecast["summary"].to_csv(folder / f"{scenario}_simulation_summary.csv", index=False)
            forecast["seats"].to_csv(folder / f"{scenario}_simulation_seats.csv", index=False)



def snapshot(name, commit, draws, offset=0, origin_tracking=0):
    folder = OUT / "results" / name
    folder.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory() as temporary:
        code = subprocess.check_output(["git", "-C", ROOT, "archive", commit, "SRC", "data"])
        with tarfile.open(fileobj=BytesIO(code)) as archive:
            archive.extractall(temporary, filter="data")
        env = dict(os.environ, PYTHONPATH=os.pathsep.join([temporary, os.environ.get("PYTHONPATH", "")]))
        command = [sys.executable, str(__file__), "--worker", str(folder), "--draws", str(draws), "--offset", str(offset), "--origin-tracking", str(origin_tracking)]
        subprocess.run(command, cwd=temporary, env=env, check=True)


def compare(draws, head):
    import shutil

    head = subprocess.check_output(["git", "-C", ROOT, "rev-parse", head], text=True).strip()
    base = "690c175"
    first = subprocess.check_output(
        ["git", "-C", ROOT, "rev-list", "--reverse", f"{base}..{head}"], text=True
    ).split()[0]
    shutil.copytree(OUT.parent / "phase3_review/results/3", OUT / "results/0", dirs_exist_ok=True)
    with ThreadPoolExecutor(max_workers=4) as pool:
        jobs = [pool.submit(snapshot, "1", head, draws), pool.submit(snapshot, "2", head, draws, 0, 1)]
        jobs += [pool.submit(snapshot, f"sensitivity_{offset:+.1f}", head, draws, offset, 1)
                 for offset in (-0.1, 0.1)]
        for job in jobs:
            job.result()
    summarize([base, first, head])


def summarize(commits):
    sys.path.insert(0, str(ROOT))
    from SRC.loaders import division_key
    candidates = pd.read_csv(ROOT / "data/raw/CANDIDATE_CLASSIFICATION.csv")
    formal = candidates.groupby(candidates.Electorate.map(division_key)).PrimaryVotes.sum()
    summaries, changes, simulations, seat_probabilities = [], [], [], []
    for scenario in SCENARIOS:
        previous = original = previous_probabilities = baseline_probabilities = None
        for i,commit in enumerate(commits):
            run = pd.read_csv(OUT / "results" / str(i) / f"{scenario}_central.csv").set_index("division_key")
            if original is None:
                original = run
            row = {"scenario": scenario, "item": i, "commit": commit,
                   "winner_changes_vs_baseline": int(run.winner.ne(original.winner).sum())}
            weights = formal.reindex(run.index)
            row.update({f"{p}_primary_pct": (run[p] * weights).sum() / weights.sum() * 100 for p in PARTIES})
            row.update({f"{p}_seats": int(run.winner.eq(p).sum()) for p in PARTIES})
            if previous is not None:
                different = run.winner.ne(previous.winner)
                row["winner_changes_vs_previous"] = int(different.sum())
                for seat in run.index[different]:
                    changes.append([scenario, i, seat, previous.at[seat,"winner"], run.at[seat,"winner"]])
            path = OUT / "results" / str(i) / f"{scenario}_simulation_summary.csv"
            if path.exists():
                for party in pd.read_csv(path).itertuples():
                    simulations.append([scenario,i,party.Party,party.Average])
            probability_path = path.with_name(f"{scenario}_simulation_seats.csv")
            if probability_path.exists():
                probability_columns = [party + " win %" for party in PARTIES]
                current = pd.read_csv(probability_path).set_index("division_key")[probability_columns]
                if baseline_probabilities is None:
                    baseline_probabilities = current
                for reference, reference_table in (("base", baseline_probabilities),
                                                   ("previous", previous_probabilities)):
                    if reference_table is None or i == 0:
                        continue
                    changes_pp = current.subtract(reference_table).rename(columns=dict(zip(probability_columns, PARTIES)))
                    changes_pp = changes_pp.rename_axis(index="seat", columns="party")
                    changes_pp = changes_pp.stack().rename("win_probability_delta_pp").reset_index()
                    changes_pp = changes_pp[changes_pp.win_probability_delta_pp.abs().gt(1e-9)]
                    seat_probabilities.append(changes_pp.assign(scenario=scenario, stage=i, reference=reference))
                previous_probabilities = current
            previous = run
            summaries.append(row)
        for seat in run.index[run.winner.ne(original.winner)]:
            changes.append([scenario, "combined", seat, original.at[seat,"winner"], run.at[seat,"winner"]])
    pd.DataFrame(summaries).to_csv(OUT / "national_and_seats_by_item.csv", index=False)
    pd.DataFrame(changes, columns=["scenario","item","seat","before","after"]).to_csv(OUT / "winner_changes.csv", index=False)
    simulation = pd.DataFrame(simulations, columns=["scenario","item","party","mean_seats"])
    if not simulation.empty:
        simulation["change_from_previous"] = simulation.groupby(["scenario","party"]).mean_seats.diff()
    simulation.to_csv(OUT / "simulation_by_item.csv", index=False)
    if seat_probabilities:
        pd.concat(seat_probabilities).to_csv(OUT / "seat_probability_changes.csv", index=False)
    for scenario in SCENARIOS:
        final = pd.read_csv(OUT / f"results/2/{scenario}_central.csv")
        final.nlargest(15, "ON")[["division_key", "ON", "winner"]].to_csv(
            OUT / f"{scenario}_top_15.csv", index=False)
        pair = final[(final.winner.eq("ALP") & final.runner_up.eq("ON"))
                     | (final.winner.eq("ON") & final.runner_up.eq("ALP"))]
        pair.nsmallest(15, "winner_pct").to_csv(OUT / f"{scenario}_closest_alp_on.csv", index=False)
        holder = pd.read_csv(OUT / f"results/1/{scenario}_central.csv")
        holder_pair = holder[(holder.winner.eq("ALP") & holder.runner_up.eq("ON"))
                             | (holder.winner.eq("ON") & holder.runner_up.eq("ALP"))]
        holder_pair.nsmallest(15, "winner_pct").to_csv(
            OUT / f"{scenario}_holder_closest_alp_on.csv", index=False)
        outputs = []
        for label in ("sensitivity_-0.1", "2", "sensitivity_+0.1"):
            folder = OUT / "results" / label
            run = pd.read_csv(folder / f"{scenario}_central.csv")
            result = run.winner.value_counts().reindex(PARTIES, fill_value=0).rename("central_seats").rename_axis("party").reset_index()
            sim = folder / f"{scenario}_simulation_summary.csv"
            if sim.exists():
                result["mean_seats"] = result.party.map(pd.read_csv(sim).set_index("Party").Average)
            outputs.append(result.assign(setting=label))
        pd.concat(outputs).to_csv(OUT / f"{scenario}_sensitivity.csv", index=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--draws", type=int, default=200)
    parser.add_argument("--head", default="HEAD")
    parser.add_argument("--worker", type=Path)
    parser.add_argument("--offset", type=float, default=0)
    parser.add_argument("--origin-tracking", type=int, default=0)
    args = parser.parse_args()
    if args.worker:
        worker(args.worker,args.draws,args.offset,args.origin_tracking)
    else:
        compare(args.draws,args.head)
