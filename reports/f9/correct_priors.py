"""Apply equal Liberal/National blends and effective-seat endpoint shrinkage."""
from pathlib import Path
import sys
import pandas as pd

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[1]
sys.path.insert(0, str(ROOT))
from SRC.evidence import shrink_distribution


def main():
    raw = ROOT/"data/raw"
    phase3 = OUT.parent/"phase3_review"
    profiles = pd.read_csv(raw/"COALITION_ON_FLOWS.csv")
    for field, rows in profiles.groupby("Field"):
        components = rows[rows.Party.isin(["LP", "NP"])]
        merged = profiles.Party.eq("LNP") & profiles.Field.eq(field)
        profiles.loc[merged, ["Central", "Spread", "Selection"]] = [
            components.Central.mean(), components.Spread.max(), "Equal Liberal and National blend"]
    profiles.to_csv(raw/"COALITION_ON_FLOWS.csv", index=False)
    pairs = pd.read_csv(raw/"IDEOLOGY_ENDPOINT_PAIRS.csv")
    endpoints = pd.read_csv(phase3/"aec_endpoint_evidence.csv")
    for (origin,field), rows in pairs.groupby(["Origin","Field"]):
        donors = endpoints[endpoints.origin.eq(origin) & endpoints.field.eq(field)]
        seat = donors.groupby(["year","seat","recipient"]).votes.sum()
        shares = seat / seat.groupby(level=[0,1]).transform("sum")
        variance = shares.groupby(level="recipient").var(ddof=0).to_dict()
        measured = dict(zip(rows.Recipient,rows.Share))
        fitted, weight = shrink_distribution(measured, dict(zip(rows.Recipient,rows.Old)),
                                             rows.Recipient.tolist(), rows.SeatElections.iloc[0],
                                             variance, 1)
        for row in rows.itertuples():
            pairs.loc[row.Index, ["EndpointShare","Share","EvidenceWeight","ChangePP"]] = [
                row.Share, fitted[row.Recipient], weight, 100*(fitted[row.Recipient]-row.Share)]
    pairs.to_csv(raw/"IDEOLOGY_ENDPOINT_PAIRS.csv", index=False)
    pairs[pairs.ChangePP.abs().gt(2)].to_csv(OUT/"endpoint_changes_over_2pp.csv", index=False)


if __name__ == "__main__":
    main()
