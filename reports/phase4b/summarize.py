"""Assemble cumulative calibration and release comparison tables."""
from pathlib import Path
import pandas as pd

OUT = Path(__file__).resolve().parent


def calibration():
    names = ["phase4_baseline","preferences","national_t","ind_wave","widen_heldout","widen_release_fit"]
    rows, totals = [], []
    for sequence,name in enumerate(names):
        folder = OUT/f"stage{sequence}" if sequence else OUT.parent/"phase4"
        coverage=pd.read_csv(folder/"historical_coverage.csv").query("model == 'fitted'")
        brier=pd.read_csv(folder/"historical_winner_brier.csv").query("model == 'fitted'").groupby("year").brier.mean()
        totals.append(pd.read_csv(folder/"historical_seat_totals.csv").query("model == 'fitted'").assign(stage=name))
        for (year,level),group in coverage.groupby(["year","interval"]):
            values=group.set_index("endpoint").coverage
            rows.append(dict(stage=name,year=year,nominal=level,close_margin=values["margin_close"],
                             overall_margin=values["margin"],mean_primary=values.drop(["margin_close","margin"]).mean(),
                             winner_brier=brier[year]))
    pd.DataFrame(rows).to_csv(OUT/"calibration_by_stage.csv",index=False)
    pd.concat(totals,ignore_index=True).to_csv(OUT/"seat_totals_by_stage.csv",index=False)


def release():
    rows=[]
    for scenario in ("current","on28"):
        folder=OUT/"release"/scenario
        draws=pd.read_csv(folder/"counts.csv")
        for level in (.8,.9,.95):
            lower,upper=draws.quantile([(1-level)/2,(1+level)/2],interpolation="nearest").to_numpy()
            rows.extend([scenario,level,party,lo,hi] for party,lo,hi in zip(draws,lower,upper))
    pd.DataFrame(rows,columns=["scenario","nominal","party","lower","upper"]).to_csv(
        OUT/"release_seat_intervals.csv",index=False)


if __name__=="__main__":
    calibration()
    if all((OUT/"release"/s/"counts.csv").exists() for s in ("current","on28")):
        release()
