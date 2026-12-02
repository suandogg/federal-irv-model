"""Audit AEC first-preference endpoints and build missing two-candidate priors."""
from pathlib import Path
import sys
import pandas as pd

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[1]
SOURCE = ROOT.parent / "analysis/origin_flows_2026_12/origin_tcp_endpoints.csv"
PARTIES = {"ALP","LNP","GRN","ON","IND","OTH"}


def collect():
    raw = pd.read_csv(SOURCE)
    groups = ["year","StateAb","DivisionID","DivisionNm","FromCandidateID","FromCandidatePartyAb"]
    dates = {2022:"2022-05-21",2025:"2025-05-03"}
    records = []
    for (year,state,division,seat,candidate,official), rows in raw.groupby(groups):
        if rows.ToCandidateID.nunique() != 2 or rows.TransferCount.sum() <= 0:
            continue
        categories = rows.ToCandidatePartyAb.map(category)
        origin = category(official)
        if len(set(categories)) != 2:
            continue
        field = "+".join(sorted(categories))
        for row, recipient in zip(rows.itertuples(), categories):
            records.append(dict(year=year,state=state,seat=seat,candidate=candidate,
                                origin_party=official,origin=origin,field=field,recipient=recipient,
                                votes=row.TransferCount,ballots=rows.TransferCount.sum(),
                                share=row.TransferCount/rows.TransferCount.sum(),date=dates[year],
                                source=f"https://results.aec.gov.au/{31496 if year==2025 else 27966}/Website/HouseDivisionPage-{31496 if year==2025 else 27966}-{division}.htm"))
    return pd.DataFrame(records)


def category(code):
    if code in {"LP","NP","CLP"}:
        return "LNP"
    if code == "GVIC":
        return "GRN"
    return code if code in PARTIES else "OTH"


def build_directional(endpoints):
    phase3 = OUT.parent/"phase3_2026_12"
    evidence = pd.read_csv(phase3/"coalition_on_evidence.csv")
    profiles = pd.read_csv(OUT/"coalition_on_before.csv")
    greens = evidence[evidence.coalition_party.eq("GRN")]
    endpoint = endpoints[endpoints.recipient.eq("ON")]
    endpoint = endpoint[endpoint.origin.eq("LNP") | (endpoint.origin.eq("GRN") & endpoint.field.eq("ALP+ON"))]
    endpoint.assign(jurisdiction="federal", basis="AEC primary-origin endpoint", card="unverified").to_csv(
        OUT/"directional_endpoint_evidence.csv",index=False)
    changes = []
    for row in profiles.itertuples():
        field = "ALP+ON" if row.Field == "ALP+GRN+ON" else row.Field
        direct = endpoint[endpoint.origin.eq("LNP") & endpoint.field.eq(field)]
        if row.Party != "LNP":
            direct = direct[direct.origin_party.eq(row.Party)]
        if direct.empty:
            continue
        weights = direct.year.map({2022:0.5,2025:1})
        centre = (direct.share * weights).sum() / weights.sum()
        if row.Field == "ALP+GRN+ON":
            centre *= .85
        if pd.notna(row.OpenCardLowerBound):
            centre = max(centre, min(.99,row.OpenCardLowerBound+.03))
        profiles.loc[row.Index,["Central","Support","Selection"]] = [
            centre,len(direct),"AEC primary-origin endpoint" + (" analogue" if field != row.Field else "")]
        changes.append([row.Party,row.Field,"ON",row.Central,centre])
    profiles.to_csv(ROOT/"data/raw/COALITION_ON_FLOWS.csv",index=False)
    direct = endpoint[endpoint.origin.eq("GRN")]
    summary = [["federal primary-origin endpoint","ALP+ON",len(direct),direct.share.mean(),.8]]
    for region,weight in [("federal",.15),("WA",.05),("SA",0)]:
        field = "ALP+ON" if region == "SA" else "wider"
        group = greens[greens.jurisdiction.eq(region) & greens.field_group.eq(field)]
        summary.append([region,field,len(group),group.share_to_on.mean(),weight])
    summary = pd.DataFrame(summary,columns=["source","field","observations","mean_on","weight"])
    centre = min((summary.mean_on*summary.weight).sum(),summary.iloc[-1].mean_on)
    summary.to_csv(OUT/"greens_weights.csv",index=False)
    changes.append(["GRN","ALP+ON","ON",.1732266864383829,centre])
    pd.DataFrame([dict(Field="ALP+ON",ShareToON=centre)]).to_csv(
        ROOT/"data/raw/GREENS_ON_FINAL.csv",index=False)
    changes = pd.DataFrame(changes,columns=["Origin","Field","Recipient","Old","Share"])
    changes["ChangePP"] = 100*(changes.Share-changes.Old)
    changes.to_csv(OUT/"directional_changes.csv",index=False)


def main():
    endpoints = collect()
    build_directional(endpoints)
    endpoints.to_csv(OUT/"aec_endpoint_evidence.csv",index=False)
    category_evidence = pd.read_csv(ROOT/"data/raw/CATEGORY_PREF_FLOWS_LONG.csv")
    observed = set(zip(category_evidence.Eliminated,category_evidence.AliveSet))
    prior = pd.read_csv(ROOT/"data/raw/IDEOLOGY.csv").set_index("Eliminated")
    pairs = endpoints.groupby(["origin","field"])
    changes = []
    for (origin,field), group in pairs:
        parties = field.split("+")
        if origin in parties or (origin,field) in observed or (origin,field) in {
            ("GRN","ALP+ON"), ("LNP","ALP+ON"), ("LNP","IND+ON"),
        }:
            continue
        group = group.assign(weight=group.year.map({2022:0.5,2025:1}))
        group["weighted_votes"] = group.votes * group.weight
        seat = group.groupby(["year","seat","recipient"])[["weighted_votes","weight"]].agg(
            {"weighted_votes":"sum","weight":"first"}).reset_index()
        seat["share"] = seat.weighted_votes / seat.groupby(["year","seat"]).weighted_votes.transform("sum")
        for party in parties:
            rows = seat[seat.recipient.eq(party)]
            new = (rows.share * rows.weight).sum() / rows.weight.sum()
            old = prior.at[origin,party] / prior.loc[origin,parties].sum()
            changes.append(dict(Origin=origin,Field=field,Recipient=party,Share=new,Old=old,
                                SeatElections=len(rows),ChangePP=100*(new-old)))
    pd.DataFrame(changes).to_csv(ROOT/"data/raw/IDEOLOGY_ENDPOINT_PAIRS.csv",index=False)


if __name__ == "__main__":
    main()
