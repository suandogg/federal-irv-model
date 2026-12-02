"""Fit parcel routes with local endpoint constraints and observed whole-pile margins."""
import csv
from collections import defaultdict
from pathlib import Path
import sys

import numpy as np
import pandas as pd

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[1]
SOURCE = ROOT.parent / "analysis/origin_flows_2026_12"
sys.path.insert(0, str(ROOT))
from SRC.constants import PARTIES
from SRC.origin_tracking import balance


def prepare():
    endpoints = pd.read_csv(SOURCE/"origin_tcp_endpoints.csv")
    rows = pd.read_csv(SOURCE/"evidence_long.csv")
    groups = ["year","division_id"]
    catalogs = {}
    for key, counts in rows.groupby(groups):
        origin = dict(zip(counts.holder_id,counts.holder_category))
        origin.update(zip(counts.recipient_id,counts.recipient_category))
        first = counts[counts["count"].eq(counts["count"].min())]
        initial = dict(zip(first.recipient_id,first.recipient_tally-first.transfer_votes))
        initial[first.holder_id.iloc[0]] = first.own_primaries.iloc[0]
        rounds = []
        for _, round_rows in counts.groupby("count"):
            head = round_rows.iloc[0]
            observed = dict(zip(round_rows.recipient_id,round_rows.transfer_votes))
            rounds.append((head.holder_id, observed, head.pile, head.received_votes))
        catalog = {"seat":counts.seat.iloc[0],"initial":initial,"origins":origin,"rounds":rounds,"ends":{}}
        catalogs[key] = catalog
    for (year,division,origin), group in endpoints.groupby(["year","DivisionID","FromCandidateID"]):
        key = year,division
        votes = dict(zip(group.ToCandidateID,group.TransferCount))
        if key in catalogs and sum(votes.values()) > 0:
            catalogs[key]["ends"][origin] = votes
    return catalogs


def profiles_for(catalog):
    """Reconstruct feasible parcels, retaining direct and latent evidence separately."""
    categories, endpoints = catalog["origins"], catalog["ends"]
    parcels = {candidate:{candidate:float(votes)} for candidate,votes in catalog["initial"].items()}
    records = []
    for holder, observed, pile, received in catalog["rounds"]:
        recipients = list(observed)
        amounts = np.array(list(observed.values()),dtype=float)
        if amounts.sum() <= 0:
            parcels.pop(holder, None)
            continue
        base = amounts / amounts.sum()
        field = "+".join(sorted({categories[candidate] for candidate in recipients}))
        held = parcels.pop(holder)
        origins, masses = list(held), np.array(list(held.values()))
        own = endpoints.get(holder, {})
        exact_own = own.keys() == observed.keys() and all(0 <= own[r] <= observed[r] for r in recipients)
        direct_last = exact_own and holder in held and abs(sum(own.values()) - held[holder]) < .5
        proposals = []
        for origin in origins:
            endpoint = endpoints.get(origin, {})
            guess = base.copy()
            if len(endpoint) == 2 and endpoint.keys() <= observed.keys():
                mask = [r in endpoint for r in recipients]
                end = np.array([endpoint.get(r,0) for r in recipients],dtype=float)
                guess[mask] = .25*base[mask] + .75*base[mask].sum()*end[mask]/end.sum()
            proposals.append(guess)
        if direct_last and len(origins) > 1:
            own_index = origins.index(holder)
            own_votes = np.array([own[r] for r in recipients])
            other_rows = [i for i in range(len(origins)) if i != own_index]
            allocations = np.zeros((len(origins),len(recipients)))
            allocations[own_index] = own_votes
            allocations[other_rows] = balance(np.array(proposals)[other_rows],masses[other_rows],
                                              amounts-own_votes)
        else:
            allocations = balance(proposals,masses,amounts)
        for origin, distribution in zip(origins, allocations):
            status = "direct" if received == 0 or (direct_last and origin == holder) else "latent"
            by_category = defaultdict(float)
            for recipient, amount in zip(recipients,distribution):
                by_category[categories[recipient]] += amount
                if amount > 0:
                    destination = parcels[recipient]
                    destination[origin] = destination.get(origin,0) + amount
            donor = "SELF" if status == "direct" else categories[holder]
            records.append(((donor,categories[origin],field),status,dict(by_category)))
        records.append(((categories[holder],"*",field),"holder",
                        {category:sum(observed[r] for r in recipients if categories[r] == category)
                         for category in field.split("+")}))
    for origin, end in endpoints.items():
        if origin not in categories or not end.keys() <= categories.keys():
            continue
        by_category = {categories[r]:v for r,v in end.items()}
        if len(by_category) == 2:
            field = "+".join(sorted(by_category))
            records.append((("*",categories[origin],field),"endpoint",by_category))
    return records


def fit(records, excluded=()):
    """Aggregate seat-election distributions with each donor given equal influence."""
    pool = defaultdict(list)
    for seat, rows in records.items():
        if seat in excluded:
            continue
        within = defaultdict(lambda: defaultdict(float))
        for key,status,votes in rows:
            for recipient,mass in votes.items():
                within[(key,status)][recipient] += mass
        for key,counts in within.items():
            total = sum(counts.values())
            if total > 0:
                pool[key].append({p:v/total for p,v in counts.items()})
    result = {}
    for (key,status), rows in sorted(pool.items(),key=lambda item: item[0][1] == "direct"):
        profile = {p:sum(r.get(p,0) for r in rows)/len(rows) for p in key[2].split("+")}
        result[key] = profile, status, len(rows)
    return result


def main():
    catalogs = prepare()
    records = {key:profiles_for(catalog) for key,catalog in catalogs.items()}
    routes = fit(records)
    output = ROOT/"data/derived/ORIGIN_ROUTES.csv"
    with output.open("w") as stream:
        writer = csv.DictWriter(stream,["holder","origin","field","status","observations",*PARTIES])
        writer.writeheader()
        for (holder,origin,field),(shares,status,count) in sorted(routes.items()):
            if status != "holder":
                writer.writerow(dict(holder=holder,origin=origin,field=field,status=status,
                                     observations=count,**shares))


if __name__ == "__main__":
    main()
