"""Election and seat holdouts from candidate-level AEC primary counts."""
import pandas as pd

from fit_routes import OUT, SOURCE, fit, prepare, profiles_for
from SRC.origin_tracking import move_parcels


def empirical(catalog):
    totals = dict(catalog["initial"])
    for holder, observed, _, _ in catalog["rounds"]:
        totals.pop(holder)
        for recipient,value in observed.items():
            totals[recipient] += value
    winner,runner = sorted(totals,key=totals.get,reverse=True)
    return winner, runner, 100*(totals[winner]/sum(totals.values())-.5)


def holder_weights(catalog, holder, recipients, votes, models):
    types = catalog["origins"]
    field = set(types[x] for x in recipients)
    exact = models.get((types[holder],"*","+".join(sorted(field))))
    if exact:
        shares = exact[0]
    else:
        # Train-only marginal transfer shares, reprojected to the field.
        comparable = [row for (category,origin,_),row in models.items()
                      if category == types[holder] and origin == "*"]
        shares = {party:sum(row[0].get(party,0)*row[2] for row in comparable)+1
                  for party in field}
    group_totals = {party:sum(votes[r] for r in recipients if types[r] == party)
                    for party in field}
    by_entity = {r:shares.get(types[r],0)*votes[r]/max(group_totals[types[r]],1e-10)
                 for r in recipients}
    total = sum(by_entity.values())
    return {r:v/total for r,v in by_entity.items()} if total else dict.fromkeys(recipients,1/len(recipients))


def forecast(catalog, models, tracking, last_only=False):
    types = catalog["origins"]
    initial = catalog["initial"]
    ids = {candidate:f"{category}:{candidate}" for candidate,category in types.items()}
    raw_ids = {entity:candidate for candidate,entity in ids.items()}
    fitted = {key:value for key,value in models.items() if value[1] != "holder"}
    votes = dict(initial)
    parcels = {ids[x]:{ids[x]:v} for x,v in votes.items()}
    historical_rounds = iter(catalog["rounds"])
    while len(votes) > 2:
        observed = None
        if last_only:
            holder, observed, _, _ = next(historical_rounds)
            recipients = tuple(observed)
        else:
            holder = min(votes,key=lambda candidate:(votes[candidate],candidate))
            recipients = tuple(sorted(set(votes)-{holder}))
        weights = holder_weights(catalog, holder, recipients, votes, models)
        earlier_observed = observed is not None and len(recipients) > 2
        if earlier_observed:
            weights = {r:v/sum(observed.values()) for r,v in observed.items()}
        mass = votes.pop(holder)
        if tracking:
            moves,_ = move_parcels(parcels, ids[holder], tuple(ids[r] for r in recipients),
                                   {ids[r]:v for r,v in weights.items()}, fitted,
                                   anchor=earlier_observed)
            for recipient,value in moves.items():
                votes[raw_ids[recipient]] += value
        else:
            for recipient,value in weights.items():
                votes[recipient] += mass*value
    winner,runner = sorted(votes,key=votes.get,reverse=True)
    return winner,runner,100*(votes[winner]/sum(votes.values())-.5)


def group_metrics(frame):
    output = []
    for (fold,mode,close), rows in frame.groupby(["fold","mode","close"]):
        same_pair = rows[rows.pair_correct]
        output.append(dict(fold=fold,mode=mode,close=close,seats=len(rows),
                           winner_correct=int(rows.winner_correct.sum()),
                           final_pair_correct=len(same_pair),
                           margin_mae_pp=rows.margin_error.abs().mean(),
                           matching_pair_margin_mae_pp=same_pair.margin_error.abs().mean()))
    return pd.DataFrame(output)


def main():
    catalogs = prepare()
    observations = {key:profiles_for(c) for key,c in catalogs.items()}
    transplants = {year:fit({k:r for k,r in observations.items() if k[0] != year})
                   for year in (2022,2025)}
    same_year = {k:r for k,r in observations.items() if k[0] == 2025}
    task_d = pd.read_csv(SOURCE/"final_transfer_counterfactual.csv")
    flips = set(zip(task_d[task_d.would_flip].year,task_d[task_d.would_flip].division_id))
    details, counterfactual = [], []
    for key,catalog in catalogs.items():
        year,_ = key
        actual_winner,actual_runner,actual_margin = empirical(catalog)
        variants = [(f"{2025 if year==2022 else 2022} to {year}",transplants[year])]
        if year == 2025:
            variants.append(("2025 leave one seat out",fit(same_year,excluded={key})))
        for fold, model in variants:
            for mode in ("holder","parcel"):
                winner,runner,margin = forecast(catalog,model,mode=="parcel")
                details.append(dict(fold=fold,year=year,seat=catalog["seat"],mode=mode,
                                    actual_winner=actual_winner,winner=winner,runner=runner,
                                    actual_runner=actual_runner,actual_margin=actual_margin,
                                    predicted_margin=margin,close=actual_margin<2,
                                    winner_correct=winner==actual_winner,
                                    pair_correct={winner,runner}=={actual_winner,actual_runner},
                                    margin_error=(margin if winner==actual_winner else -margin)-actual_margin))
        if key in flips:
            winner,_,margin = forecast(catalog,transplants[year],True,last_only=True)
            holder,_,holder_margin = forecast(catalog,transplants[year],False,last_only=True)
            counterfactual.append(dict(year=year,seat=catalog["seat"],actual_winner=actual_winner,
                                       parcel_winner=winner,actual_margin_pp=actual_margin,
                                       held_out_holder_winner=holder, holder_restored=holder==actual_winner,
                                       holder_signed_margin_pp=holder_margin if holder==actual_winner else -holder_margin,
                                       parcel_signed_margin_pp=margin if winner==actual_winner else -margin,
                                       restored=winner==actual_winner))
    frame = pd.DataFrame(details)
    frame.to_csv(OUT/"holdout_detail.csv",index=False)
    group_metrics(frame).to_csv(OUT/"holdout_summary.csv",index=False)
    pd.DataFrame(counterfactual).to_csv(OUT/"task_d_counterfactual.csv",index=False)


if __name__ == "__main__":
    main()
