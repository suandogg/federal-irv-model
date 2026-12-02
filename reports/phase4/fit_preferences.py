"""Fit log-share change scales on comparable federal fields."""
import json
import sys

import numpy as np
import pandas as pd

from history import OUT, ROOT
sys.path.insert(0,str(OUT.parent/"f9"))
from fit_routes import prepare, profiles_for, fit  # noqa: E402


def log_changes(first, second):
    parties = sorted(first)
    x = np.log([first[p]+.01 for p in parties])
    y = np.log([second[p]+.01 for p in parties])
    delta = y-x
    return (delta-delta.mean()).tolist()


def robust_sd(values):
    return float(np.median(np.abs(values)) / (.67448975*np.sqrt(2)))


def main():
    catalogs = prepare()
    history = {key:profiles_for(catalog) for key,catalog in catalogs.items()}
    models = {year:fit({k:rows for k,rows in history.items() if k[0]==year})
              for year in (2022,2025)}
    pairs = {}
    for key in models[2022].keys() & models[2025].keys():
        left,status,n = models[2022][key]
        right,right_status,m = models[2025][key]
        if status == right_status and min(n,m) >= 2 and len(left)>1:
            pairs.setdefault(status,[]).extend(log_changes(left,right))
    exact = []
    states = {}
    for key,catalog in catalogs.items():
        holder_profiles = fit({key:history[key]})
        for profile,(shares,status,_) in holder_profiles.items():
            if status=="holder":
                states.setdefault((catalog["seat"],profile),{})[key[0]]=shares
    for years in states.values():
        if len(years)==2 and len(years[2022])>1:
            exact.extend(log_changes(years[2022],years[2025]))
    # Matched observed fields inform exact and pooled widths. Broader
    # transport uses the upper quartile of pooled within-field shifts.
    exact_sd = robust_sd(exact)
    pooled_sd = robust_sd(pairs["holder"])
    generic_sd = float(np.quantile(np.abs(pairs["holder"]),.75)/(1.150349*np.sqrt(2)))
    latent = robust_sd(pairs["latent"])
    endpoint = robust_sd(pairs["endpoint"])
    fits = {"PREF_EXACT_LOG_SD":exact_sd,"PREF_POOLED_LOG_SD":pooled_sd,
            "PREF_GENERIC_LOG_SD":max(generic_sd,pooled_sd),
            "PREF_CLASS_ON_LOG_SD":0,
            "PARCEL_LATENT_LOG_SD":latent,"PARCEL_ENDPOINT_LOG_SD":endpoint}
    output = {"widths":fits,
              "matched_log_coordinates":{k:len(v) for k,v in pairs.items()}|{"exact":len(exact)},
              "coalition_on_spread":"retained; cross-election exact federal comparisons unavailable"}
    (OUT/"preference_fits.json").write_text(json.dumps(output,indent=2)+"\n")
    print(output)


if __name__=="__main__":
    main()
