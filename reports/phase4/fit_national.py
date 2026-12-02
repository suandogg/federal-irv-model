"""Estimate polling errors with election-level observations and horizon variance."""
import json
import numpy as np
import pandas as pd

from history import OUT, ROOT, PARTIES, DATES, returns, candidates


def errors():
    polls = pd.read_csv(OUT/"data/historical_polls.csv",parse_dates=["MidDate"])
    poll_columns = {"ALP":"ALP FP","LNP":"LNP FP","GRN":"GRN FP","ON":"ONP FP"}
    polls = polls.rename(columns={source:party for party,source in poll_columns.items()})
    polls = polls.dropna(subset=PARTIES[:3])
    records = []
    previous = None
    for year,date in DATES.items():
        election = pd.Timestamp(date)
        result = returns(year).sum()
        result = result / result.sum() * 100
        if previous is None:
            # AEC archive begins in 2004 for this analysis. This is the pooled
            # fallback from later historical IND shares, not knowledge of 2004.
            split = .21
        else:
            split = previous.IND/(previous.IND+previous.OTH)
        previous = result
        for months in (0,6,12,18):
            cutoff = election-pd.DateOffset(months=months)
            age = (cutoff-polls.MidDate).dt.days
            group = polls[(age>=0) & (age<=(7 if months==0 else 42))].copy()
            if group.empty:
                continue
            # Cap prolific houses at one observation and decay by midpoint age.
            group = group.sort_values("MidDate").drop_duplicates("Firm",keep="last")
            weight = np.exp2(-(cutoff-group.MidDate).dt.days/(7 if months==0 else 21))
            target = (group[PARTIES[:3]].multiply(weight,axis=0).sum()/weight.sum()).to_dict()
            on_valid = group.ON.notna()
            target["ON"] = np.average(group.loc[on_valid,"ON"],weights=weight[on_valid]) if on_valid.any() else None
            # Published polls rarely separate IND. The previous election's
            # residual split is explicit and used only for inferred errors.
            combined = 100-sum(target[p] for p in PARTIES[:3])-(target["ON"] if target["ON"] is not None else result.ON)
            target["IND"],target["OTH"] = combined*split, combined*(1-split)
            for party in PARTIES:
                estimate = target[party]
                records.append(dict(year=year,months=months,party=party,polls=len(group),
                                    named_on_polls=int(on_valid.sum()),poll=estimate,result=result[party],
                                    error=result[party]-estimate if estimate is not None else None,
                                    basis=("residual split" if party in ("IND","OTH") else "reported")))
    return pd.DataFrame(records)


def fit(history):
    widths = {}
    for p,rows in history.groupby("party"):
        final = rows[rows.months.eq(0)].error.dropna()
        baseline = max(float(np.mean(final**2)) if len(final) else 1, .25)
        later = rows[rows.months.gt(0)].dropna(subset=["error"])
        x = later.months.to_numpy()/12
        rate = max(0,float(x@(later.error.to_numpy()**2-baseline)/(x@x)))
        widths[p] = {"day_pp":baseline**.5,"variance_per_year":rate,"final_elections":len(final)}
    wide = history.pivot(index=["year","months"],columns="party",values="error").reindex(columns=PARTIES)
    scale = pd.DataFrame([{p:(widths[p]["day_pp"]**2 + widths[p]["variance_per_year"]*m/12)**.5
                           for p in PARTIES} for _,m in wide.index],index=wide.index)
    empirical = (wide/scale).corr(min_periods=5).fillna(0).to_numpy()
    # Pool across horizons and shrink toward independence for eight election clusters.
    corr = .45*empirical+.55*np.eye(len(PARTIES))
    vals,vec = np.linalg.eigh(corr)
    corr = (vec*np.maximum(vals,.05))@vec.T
    sigmas = np.sqrt(corr.diagonal())
    corr /= sigmas[:,None]*sigmas
    return {"party_order":PARTIES,"widths":widths,"correlation":corr.tolist(),
            "on_high_support_day_sd_floor_pp":4.5}


def main():
    df = errors()
    df.to_csv(OUT/"national_poll_errors.csv",index=False)
    summary = (df.groupby(["party","months"]).error.agg(
        n="count",bias="mean",rmse=lambda r:float(np.sqrt(np.mean(r**2)))).reset_index())
    summary.to_csv(OUT/"national_poll_horizons.csv",index=False)
    result = fit(df)
    (ROOT/"data/raw/NATIONAL_ERROR_MODEL.json").write_text(json.dumps(result,indent=2)+"\n")


if __name__ == "__main__":
    main()
