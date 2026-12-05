"""Compile whole-pile ON transfer evidence and transport parameters."""
from pathlib import Path
import json
import sys
import numpy as np
import pandas as pd

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[1]
TASK_G = ROOT.parent / "analysis/three_cornered_2026_12"
WA_URL = "https://www.elections.wa.gov.au/sites/default/files/SGE2025/Reports/WAEC9467%20State%20Election%20Stats%2BResults%20Report%20WEB.pdf"
SA_URL = "https://apim-ecsa-production.azure-api.net/results-display/HAChange/2026-03-21/0"
FARRER_URL = "https://results.aec.gov.au/31633/Website/HouseDivisionPage-31633-118.htm"
PROFILES = ("ALP+ON", "ALP+GRN+ON", "IND+ON", "wider")
ALIASES = {"LIB":"LP","NAT":"NP","NATS":"NP","PHON":"ON","ONP":"ON","GVIC":"GRN","CLP":"LNP"}
CARD_AUDIT = OUT / "data/ecsa_2026_liberal_card_audit.csv"
FLOWS = ROOT / "data/raw/COALITION_ON_FLOWS.csv"
PARTY_ROOMS = ROOT / "data/raw/QLD_2025_COALITION_PARTY_ROOMS.csv"
NATIONAL_ALP_ON = 0.7416
rows = []

def add(seat, date, jurisdiction, party, field, share, ballots, card, use, source, n=1):
    field = "+".join(sorted({ALIASES.get(p,p) if p in ALIASES or p in {"ALP","LNP","ON","IND","GRN","LP","NP"} else "OTH" for p in field.split("+")}))
    field = "+".join(sorted({"LNP" if p in {"NP","LP"} else p for p in field.split("+")}))
    bucket = field if field in PROFILES else "wider"
    rows.append(dict(seat=seat,date=date,jurisdiction=jurisdiction,coalition_party=party,field=field,field_group=bucket,share_to_on=share,ballots=ballots,observations=n,card=card,use=use,source=source))

def name_key(name):
    return "".join(c for c in name.casefold() if c.isalnum())

def sa_counts():
    static=json.loads((TASK_G/"data/ecsa-ha-static.json").read_text())
    results=json.loads((TASK_G/"data/ecsa-ha-change.json").read_text())
    cards = pd.read_csv(CARD_AUDIT).set_index(["District", "Field"])
    directed = set(cards.index[cards.DirectedToON.eq(1)])
    parties={}
    for district in static["districts"]:
        lookup={}
        for record in district["candidates"]:
            surname,given=record["candidateName"].split(",",1)
            lookup[name_key(given+surname)]=record["partyId"]
        parties[district["districtName"]]=lookup
    for district in results["districts"]:
        distributions=district["finalDistribution"]
        if not distributions:
            continue
        name=district["districtId"]
        lookup=parties[name]
        try:
            codes={r["candidateId"]: lookup[name_key(r["candidateName"])] for r in distributions[0]["candidateResults"]}
        except KeyError:
            continue
        for count in distributions[1:]:
            origin=codes.get(count["excludedCandidateId"])
            if origin not in {"LIB","NAT","GRN"}:
                continue
            surviving=[r for r in count["candidateResults"] if not r["isExcluded"] and r["progressiveTotal"] is not None]
            on=[r for r in surviving if codes[r["candidateId"]]=="ONP"]
            n=count["excludedCandidateVotes"]
            if on and n:
                field="+".join(codes[r["candidateId"]] for r in surviving)
                canonical = "+".join(sorted(ALIASES.get(code, code) for code in field.split("+")))
                card = "directed" if origin == "LIB" and (name, canonical) in directed else "unverified"
                add(name,"2026-03-21","SA",ALIASES.get(origin,origin),field,on[0]["voteChange"]/n,n,
                    card,"central" if origin!="GRN" else "greens",SA_URL)

def federal():
    source = pd.read_csv(ROOT/"data/derived/AEC_CANDIDATE_TRANSFERS_LONG.csv")
    candidate = pd.read_csv(ROOT/"data/raw/CANDIDATE_CLASSIFICATION.csv").set_index("CandidateID").OfficialPartyCode
    for row in source[source.RecipientModelCategory.eq("ON")].itertuples():
        origin = candidate[row.EliminatedCandidateID]
        if origin not in {"LP","NP","LNP","CLP","GRN","GVIC"}:
            continue
        add(row.Electorate,"2025-05-03","federal",ALIASES.get(origin,origin),row.AliveModelCategoriesAfter.replace(">","+"),
            row.TransferShare,row.EliminatedTally,"unverified","greens" if origin in {"GRN","GVIC"} else "central",
            f"https://results.aec.gov.au/31496/Website/HouseDivisionPage-31496-{row.DivisionID}.htm")

def compile_tables():
    federal()
    add("Farrer","2026-05-09","federal","LP","IND+ON",13351/21553,21553,"directed","central",FARRER_URL)
    add("Farrer","2026-05-09","federal","NP","LP+IND+ON",1988/11354,11354,"directed","central",FARRER_URL)
    add("Farrer (primary origins)","2026-05-09","federal","NP","IND+ON",6845/9901,9901,"directed","primary-origin comparator",FARRER_URL)
    sa_counts()
    wa=pd.read_csv(OUT/"data/waec_2025_flows.csv")
    for row in wa[wa.recipient.eq("PHON")].itertuples():
        add(row.district,"2025-03-08","WA",ALIASES[row.excluded] if row.excluded in ALIASES else row.excluded,row.field,row.share,row.excluded_tally,
            "unverified","greens" if row.excluded=="GRN" else "central",f"{WA_URL}#page={row.pdf_page}")
    secret="https://antonygreen.com.au/preference-flows-at-the-secret-harbour-by-election/"
    add("Secret Harbour","2026-08-29","WA","LP","ALP+ON",3549/6018,6018,"directed","central",secret)
    add("Secret Harbour (early booth primary origins)","2026-08-29","WA","GRN","ALP+ON",.10,None,"unverified","greens partial booth",secret)
    for seat in ("Victoria 2026","NSW 2027"):
        for field in PROFILES:
            for party in ("LP","NP"):
                add(seat,None,seat,party,field,None,None,"pending","reserved",None,0)
    data=pd.DataFrame(rows)
    age=(pd.Timestamp("2026-12-01")-pd.to_datetime(data.date)).dt.days
    data["weight"]=np.where(data.use.eq("central"),data.jurisdiction.map({"federal":4,"WA":1,"SA":1}).fillna(0)*data.card.map({"directed":1,"unverified":.75}).fillna(0)*2**(-age/730),0)
    data.to_csv(OUT/"coalition_on_evidence.csv",index=False)
    central=data[data.weight.gt(0)]
    settings=[]
    for party in ("LP","NP"):
        for field in PROFILES:
            matches=central[central.field_group.eq(field)]
            own=matches[matches.coalition_party.eq(party)]
            status="same field and party"
            if own.empty:
                own=matches
                status="same field, pooled parties"
            if own.empty:
                # Transport the ALP+ON field and allow competition from Greens.
                own=central[central.field_group.eq("ALP+ON") & central.coalition_party.eq(party)]
                if own.empty:
                    own=central[central.field_group.eq("ALP+ON")]
                status="ALP+ON analogue, estimated field penalty"
            share=np.average(own.share_to_on,weights=own.weight)
            if status.startswith("ALP+ON"):
                share *= .85
            # Correlated campaign uncertainty is wider for borrowed fields.
            spread=max(.10, np.sqrt(np.average((own.share_to_on-np.average(own.share_to_on,weights=own.weight))**2,weights=own.weight)))
            if status!="same field and party":
                spread=max(.15,spread)
            if (party, field) == ("NP", "ALP+ON"):
                share = NATIONAL_ALP_ON
                status = "Adopted shrunk Nationals centre (Hunter, WA and Liberal prior)"
            settings.append(dict(Party=party,Field=field,Central=share,Spread=spread,Support=len(own),
                                 Selection=status))
    liberal = {row["Field"]: row["Central"] for row in settings if row["Party"] == "LP"}
    for row in settings:
        if (row["Party"], row["Field"]) == ("NP", "ALP+GRN+ON"):
            row.update(Central=NATIONAL_ALP_ON * liberal["ALP+GRN+ON"] / liberal["ALP+ON"],
                       Spread=0.15, Support=0,
                       Selection="Derived analogue: NP ALP+ON scaled by LP field ratio")
    fitted = pd.DataFrame(settings)
    candidates = pd.read_csv(ROOT / "data/raw/CANDIDATE_CLASSIFICATION.csv")
    coalition = candidates[candidates.Election.eq(2025) & candidates.ModelCategory.eq("LNP")].copy()
    rooms = pd.read_csv(PARTY_ROOMS).set_index("CandidateID")["WeightParty"]
    coalition["WeightParty"] = coalition.CandidateID.map(rooms).fillna(coalition.OfficialPartyCode)
    votes = coalition.groupby("WeightParty").PrimaryVotes.sum().reindex(["LP", "NP"])
    weights = votes / votes.sum()
    for field, group in fitted.groupby("Field", sort=False):
        profiles = group.set_index("Party")
        settings.append(dict(
            Party="LNP", Field=field, Central=float(profiles.Central.dot(weights)),
            Spread=float(profiles.Spread.max()), Support=int(profiles.Support.sum()),
            Selection=f"2025 first-preference blend (LP {weights['LP']:.4%}, NP {weights['NP']:.4%})",
        ))
    pd.DataFrame(settings).to_csv(FLOWS,index=False)
    print(pd.DataFrame(settings).to_string(index=False))

if __name__ == "__main__":
    compile_tables()
