"""Fit and compare Phase 3 category and sufficiently observed subgroup priors."""
from pathlib import Path
import sys
import pandas as pd

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[1]
sys.path.insert(0, str(ROOT))
from SRC.constants import PARTIES
from SRC.ideology_fit import fit_prior


def observations(group):
    return [dict(zip(rows.Recipient, rows.Share))
            for _, rows in group.groupby(["Seat", "AliveSet"])]


def predict(prior, field, recipient):
    return prior[recipient] / sum(prior[p] for p in field.split("+"))


def main():
    old = pd.read_csv(OUT/"data/ideology_phase2.csv").set_index("Eliminated").to_dict("index")
    evidence = pd.read_csv(ROOT/"data/raw/CATEGORY_PREF_FLOWS_LONG.csv")
    fitted = {}
    cells, ranges = [], []
    for origin, group in evidence.groupby("Eliminated"):
        samples = observations(group)
        fit = fit_prior(samples, [p for p in PARTIES if p != origin], old[origin])
        fitted[origin] = {p: fit.get(p, 0) for p in PARTIES}
        for p in PARTIES:
            cells.append([origin,p,old[origin][p],fit.get(p,0),sum(p in row for row in samples)])
        for (field, recipient), seen in group.groupby(["AliveSet","Recipient"]):
            before = predict(old[origin],field,recipient)
            after = predict(fit,field,recipient)
            lo,hi = seen.Share.min(),seen.Share.max()
            ranges.append([origin,field,recipient,len(seen),lo,hi,before,after,
                           not lo-1e-9<=before<=hi+1e-9,not lo-1e-9<=after<=hi+1e-9])
    pd.DataFrame.from_dict(fitted,orient="index").rename_axis("Eliminated").reindex(PARTIES).to_csv(ROOT/"data/raw/IDEOLOGY.csv")
    pd.DataFrame(cells,columns=["eliminated","recipient","old","new","sample_seat_fields"]).to_csv(OUT/"ideology_cells.csv",index=False)
    range_table=pd.DataFrame(ranges,columns=["eliminated","field","recipient","samples","observed_min","observed_max","old","new","old_outside","new_outside"])
    range_table.to_csv(OUT/"observed_range_check.csv",index=False)
    candidates=pd.read_csv(ROOT/"data/raw/CANDIDATE_CLASSIFICATION.csv").set_index("CandidateID")
    transfers=pd.read_csv(ROOT/"data/derived/AEC_CANDIDATE_TRANSFERS_LONG.csv")
    transfers["subgroup"]=transfers.EliminatedCandidateID.map(candidates.CandidateSubgroup)
    output=[]
    for (origin,subgroup), group in transfers[transfers.EliminatedModelCategory.isin(["IND","OTH"])].groupby(["EliminatedModelCategory","subgroup"]):
        if subgroup=="UNRESOLVED":
            continue
        samples=[]
        for _,rows in group.groupby(["Electorate","CountNumber"]):
            observed=rows.groupby("RecipientModelCategory").TransferVotes.sum().drop(origin,errors="ignore")
            if observed.sum()>0:
                samples.append((observed/observed.sum()).to_dict())
        if len(samples)<8:
            continue
        fit=fit_prior(samples,[p for p in PARTIES if p!=origin],fitted[origin],pseudoseats=3)
        output.append(dict(Category=origin,Subgroup=subgroup,Exclusions=len(samples),
                           **{p:fit.get(p,0) for p in PARTIES}))
    pd.DataFrame(output).to_csv(ROOT/"data/raw/IDEOLOGY_SUBGROUP.csv",index=False)
    print(range_table[["old_outside","new_outside"]].mean())
    print(f"Fitted subgroups: {len(output)}")


if __name__ == "__main__":
    main()
