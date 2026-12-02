"""Estimate geographically conditioned primary swings from federal results."""
import json
from math import lgamma, log, pi
import numpy as np
import pandas as pd

from history import OUT, ROOT, PARTIES, DATES, candidates, returns


def classes():
    frame = pd.read_csv(ROOT/"data/raw/SEAT_METADATA.csv")
    return frame.set_index(frame.Division.str.strip().str.upper()).Classification.to_dict()


def primary_history():
    records = []
    years = list(DATES)
    class_lookup = classes()
    all_returns = {year:returns(year) for year in years}
    roster = {year:candidates(year).sort_values("TotalVotes").drop_duplicates(
        ["StateAb","seat","party"],keep="last").set_index(["StateAb","seat","party"])
        for year in years}
    for previous,year in zip(years,years[1:]):
        before,after = all_returns[previous], all_returns[year]
        n0,n1 = [100*raw.sum()/raw.to_numpy().sum() for raw in (before,after)]
        s0,s1 = [raw.groupby("StateAb").sum() for raw in (before,after)]
        s0,s1 = [100*d.div(d.sum(axis=1),axis=0) for d in (s0,s1)]
        a0,a1 = [100*d.div(d.sum(axis=1),axis=0) for d in (before,after)]
        for state in sorted(set(s1.index) & set(s0.index)):
            state_shift = s1.loc[state]-s0.loc[state]
            for p in PARTIES:
                records.append(dict(year=year,state=state,seat="",seat_class="",status="",party=p,
                                    residual=state_shift[p]-(n1[p]-n0[p]),level="state"))
            for seat in sorted(set(a0.loc[state].index)&set(a1.loc[state].index)):
                for p in PARTIES:
                    key = state,seat,p
                    new = roster[year].loc[key] if key in roster[year].index else None
                    old = roster[previous].loc[key] if key in roster[previous].index else None
                    if new is None:
                        continue  # forecast uses the known contest roster
                    same = old is not None and old.candidate==new.candidate
                    was_elected = old is not None and old.get("Elected")=="Y"
                    status = "incumbent" if same and was_elected else "returning" if same else "change"
                    records.append(dict(year=year,state=state,seat=seat,seat_class=class_lookup.get(seat,"Unknown"),
                                        status=status,party=p,residual=a1.loc[(state,seat),p]-a0.loc[(state,seat),p]-state_shift[p],
                                        level="seat"))
    return pd.DataFrame(records)


def rms(values):
    return float(np.sqrt(np.mean(np.asarray(values)**2)))


def geo_fit(rows):
    state = rows[rows.level.eq("state")]
    seat = rows[rows.level.eq("seat")]
    pooled = seat.groupby("party").residual.apply(rms).to_dict()
    strata = {}
    for (p,cls,status), group in seat.groupby(["party","seat_class","status"]):
        n = len(group)
        strata[f"{p}|{cls}|{status}"] = {
            "n":n,"sd_pp":float(np.sqrt((np.square(group.residual).sum()+20*pooled[p]**2)/(n+20)))}
    between_class = {}
    for p, cells in seat.groupby("party"):
        pair_sum,pairs = 0,0
        for _,cell in cells.groupby(["year","state","seat_class"]):
            values = cell.residual.to_numpy()
            pair_sum += values.sum()**2 - values@values
            pairs += len(values)*(len(values)-1)
        between_class[p] = max(0,pair_sum/max(pairs,1))**.5
    tests = []
    for p,cells in seat.groupby("party"):
        for df in (0,4,6,10):
            held = []
            for year, test in cells.groupby("year"):
                train = cells[cells.year.ne(year)]
                sd = rms(train.residual)
                z = test.residual/sd
                if df:
                    scale = np.sqrt((df-2)/df)
                    log_pdf = (lgamma((df+1)/2)-lgamma(df/2)-.5*log(df*pi)-log(scale)
                               -(df+1)/2*np.log1p((z/scale)**2/df))
                else:
                    log_pdf = -.5*(log(2*pi)+z*z)
                held.extend(log_pdf-log(sd))
            tests.append(dict(party=p,df=df,mean_log_score=float(np.mean(held)),n=len(held)))
    scoring = pd.DataFrame(tests)
    best = scoring.sort_values("mean_log_score",ascending=False).drop_duplicates("party").set_index("party").df.to_dict()
    model = {"state_pp":state.groupby("party").residual.apply(rms).to_dict(),"seat_pp":pooled,
             "group_pp":between_class,"seat_strata":strata,"df":best}
    return model,scoring


def main():
    rows = primary_history()
    rows.to_csv(OUT/"geography_residuals.csv",index=False)
    model,tests = geo_fit(rows)
    tests.to_csv(OUT/"seat_tail_validation.csv",index=False)
    (ROOT/"data/raw/GEOGRAPHY_ERROR_MODEL.json").write_text(json.dumps(model,indent=2)+"\n")


if __name__ == "__main__":
    main()
