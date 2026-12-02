"""Summarize verified release counts and compare them with Phase 4b."""
import json
from pathlib import Path

import pandas as pd

OUT = Path(__file__).resolve().parent


def main():
    results,intervals=[],[]
    for scenario in ("current","on28"):
        folder=OUT/"release"/scenario
        receipt=json.loads((folder/"receipt.json").read_text())
        counts=pd.read_csv(folder/"counts.csv")
        closest=pd.read_csv(folder/"closest.csv")
        expected={"current":16,"on28":0}
        assert counts.shape==(10000,6) and counts.sum(axis=1).eq(150).all()
        assert len(closest)==15 and closest.division_key.nunique()==15
        settings=receipt["settings"]
        assert settings["POLL_HORIZON_MONTHS"]==expected[scenario] and settings["SEED"]==20261014
        assert settings["EMPIRICAL_SEAT_SPREAD_FACTOR"]==1.5 and settings["EMPIRICAL_CORRELATED_SPREAD_FACTOR"]==1
        events=pd.read_csv(folder/"events.csv").set_index("Event")
        old=pd.read_csv(OUT.parent/f"phase4b/release/{scenario}/events.csv").set_index("Event")
        events["phase4b_probability_pct"]=old["Probability %"]
        events["change_pp"]=events["Probability %"]-events.phase4b_probability_pct
        events.assign(scenario=scenario).to_csv(folder/"phase4b_comparison.csv")
        for level in (.8,.9,.95):
            lower,upper=counts.quantile([(1-level)/2,(1+level)/2],interpolation="nearest").to_numpy()
            intervals.extend([scenario,level,p,lo,hi] for p,lo,hi in zip(counts,lower,upper))
        labels=("ALP majority","LNP majority","ON majority","Hung parliament")
        estimates=[f'{e["Probability %"]:.2f}% ± {e["MCSE pp"]:.2f} pp' for _,e in events.loc[list(labels)].iterrows()]
        results.append(f"| {scenario} | {receipt['seconds']:.1f} | {' | '.join(estimates)} |")
    pd.DataFrame(intervals,columns=["scenario","nominal","party","lower","upper"]).to_csv(
        OUT/"release_seat_intervals.csv",index=False)
    header="""# Federal Phase 4c release runs

Each scenario uses 10,000 draws, parcel counting and seed 20261014. The elapsed times are wall-clock on the development host, with both four-worker runs sharing that host. The error shown is one Monte Carlo standard error.

| Scenario | Elapsed seconds | Labor majority | Coalition majority | One Nation majority | Hung parliament |
|---|---:|---:|---:|---:|---:|
"""
    links="""

- Current polling · [Seat distribution](release/current/summary.csv) · [Government arithmetic and changes vs Phase 4b](release/current/phase4b_comparison.csv) · [Closest 15 seats](release/current/closest.csv)
- ON 28 · [Seat distribution](release/on28/summary.csv) · [Government arithmetic and changes vs Phase 4b](release/on28/phase4b_comparison.csv) · [Closest 15 seats](release/on28/closest.csv)
- [80%, 90% and 95% seat intervals](release_seat_intervals.csv)
"""
    (OUT/"RELEASE_RESULTS.md").write_text(header+"\n".join(results)+links)
    print("\n".join(results))


if __name__=="__main__":
    main()
