"""Estimate the shared displacement among historically strong IND seats."""
import json
from pathlib import Path
import sys
import numpy as np
import pandas as pd

OUT = Path(__file__).resolve().parent
sys.path.insert(0,str(OUT.parent/"phase4"))
from history import ROOT, DATES, returns
from fit_geography import classes

CLASS_WEIGHT = {"InnerMetro":1,"OuterMetro":.8,"Provincial":.85,"Rural":.75}


def donor_errors():
    rows = pd.read_csv(OUT.parent/"phase4/geography_residuals.csv")
    selected = rows[rows.level.eq("seat") & rows.party.eq("IND")].copy()
    years = list(DATES)
    records = []
    for previous,year in zip(years,years[1:]):
        prior = returns(previous)
        share = (prior.IND/prior.sum(axis=1)).rename("prior_ind")
        candidates = selected[selected.year.eq(year)].join(share,on=["state","seat"])
        strong = candidates[candidates.prior_ind.ge(.1)]
        if len(strong)>=3:
            records.append({"year":year,"strong_seats":len(strong),
                            "mean_residual_pp":strong.residual.mean(),
                            "mean_sampling_variance":strong.residual.var(ddof=1)/len(strong)})
    return pd.DataFrame(records)


def wave_width(table):
    return float(np.sqrt(max(.25,np.mean(table.mean_residual_pp**2-table.mean_sampling_variance))))


def main():
    table = donor_errors()
    table.to_csv(OUT/"ind_wave_donors.csv",index=False)
    path = ROOT.parent/"analysis/ind_propensity_2026_12/propensity_2028.csv"
    data = pd.read_csv(path)
    data["rank"] = data.p_ge10.rank(pct=True)
    data["division"] = data.DivisionNm.str.strip().str.upper()
    result = {"sd_pp":wave_width(table),"class_weight":CLASS_WEIGHT,
              "rank":dict(zip(data.division,data["rank"]))}
    (ROOT/"data/raw/INDEPENDENT_WAVE_MODEL.json").write_text(json.dumps(result,indent=2)+"\n")
    print(result["sd_pp"])


if __name__=="__main__":
    main()
