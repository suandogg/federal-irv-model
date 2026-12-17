"""Strict, sheet-controlled settings. All uncertainty defaults are provisional."""
from pathlib import Path
import math
import pandas as pd
from SRC.loaders import RAW_DIR
from SRC.constants import DEFAULT_ON_GEOGRAPHY_B, PARTIES

# Section, parameter, default, units, explanation, lower bound, upper bound.
SPECS = [
    ('Primary model','MRP_WEIGHT',0.,'fraction','Interim three-party geography weight. Zero disables MRP.',0,1),
    ('Primary model','MRP_SOURCE_FILE','MRP_SEAT_PRIMARIES.csv','CSV','Validated release in data/raw.',None,None),
    ('Primary model','MRP_PARTIES','ALP,LNP,GRN','list','Parties to rebalance within their combined primary.',None,None),
    ('Primary model','ORIGIN_TRACKING',1,'0 or 1','Use experimental first-preference parcel tracking.',0,1),
    ('National votes','UNCERTAINTY_MODEL',1,'0 or 1','Use fitted federal uncertainty; 0 reproduces the old spread method.',0,1),
    ('National votes','POLL_HORIZON_MONTHS',0,'months','Months from polling date to election day.',0,36),
    ('Preferences','PARCEL_LATENT_LOG_SD',0.160520,'log-weight SD','Federal matching-field parcel uncertainty.',0,2),
    ('Preferences','PARCEL_ENDPOINT_LOG_SD',0.105572,'log-weight SD','Federal matching-field parcel uncertainty.',0,2),
    ('Structure','ON_GEOGRAPHY_SD',0.07142857,'fraction SD','Nationally shared structural uncertainty.',0,.5),
    ('Structure','GREENS_ON_FINAL_SD',0.03880388,'fraction SD','Nationally shared structural uncertainty.',0,.5),
    ('Structure','COALITION_JUNIOR_SD',0.14476803,'fraction SD','Nationally shared structural uncertainty.',0,.5),
    ('National votes','NATIONAL_TAIL_DF',6,'degrees of freedom','0 uses Gaussian national errors; otherwise variance-matched Student-t.',0,100),
    ('Local votes','IND_WAVE_SD_PP',7.083862,'primary pp SD','Shared national displacement in strong Independent seats.',0,20),
    ('Local votes','EMPIRICAL_SEAT_SPREAD_FACTOR',1.5,'multiplier','Empirical calibration adjustment for independent seat residuals.',1,2),
    ('Local votes','EMPIRICAL_CORRELATED_SPREAD_FACTOR',1.0,'multiplier','Scale for common state and seat-class shocks.',1,2.5),
    ('Run','SIMULATIONS',200,'draws','Preview count; increase after assumptions are reviewed. Not a calibrated forecast.',1,10000),
    ('Primary model','ON_GEOGRAPHY_B',DEFAULT_ON_GEOGRAPHY_B,'logit slope','One Nation 2025 seat geography strength.',0,2),
    ('Run','SEED',20261014,'integer','Fixed seed makes repeated runs reproducible with the same inputs.',0,4294967295),
    ('Reporting','LOWER_QUANTILE',.05,'fraction','Lower endpoint of the displayed central seat-count interval.',0,.49),
    ('Reporting','UPPER_QUANTILE',.95,'fraction','Upper endpoint of the displayed central seat-count interval.',.51,1),
    ('Local votes','REGION_PRIMARY_SD_PP',.75,'primary pp SD','Scale control: 0.75 applies the fitted federal state SDs by party.',0,10),
    ('Local votes','SEAT_PRIMARY_SD_PP',1.5,'primary pp SD','Scale control: 1.5 applies fitted federal seat and seat-class SDs.',0,15),
    ('Preferences','PREF_EXACT_LOG_SD',0.248947,'log-weight SD','Observed exact seat/candidate evidence; provisional transport uncertainty.',0,1),
    ('Preferences','PREF_POOLED_LOG_SD',0.172173,'log-weight SD','Pooled, projected or shrunk federal evidence; provisional.',0,1),
    ('Preferences','PREF_GENERIC_LOG_SD',0.198563,'log-weight SD','Matrix, ideology, special assumptions and fallback flows; provisional.',0,1),
    ('Preferences','PREF_CLASS_ON_LOG_SD',0.000000,'log-weight SD','ON recipient shock shared within a seat classification.',0,1),
    ('Candidate effects','RETIREMENT_EFFECT_SD_PP',.3,'primary pp SD','Shared uncertainty in the default retirement penalty (Victorian FORECAST PARAMS); seat overrides stay fixed.',0,5),
    ('Candidate effects','SOPHOMORE_EFFECT_SD_PP',.3,'primary pp SD','Shared uncertainty in the default first re-election bonus (Victorian FORECAST PARAMS); seat overrides stay fixed.',0,5),
]
FEDERAL_NATIONAL_DAY_SD = [1.7700599083233994, 1.4833226411986435, 0.901260945986592, 1.0170068387937632, 1.7643734997041445, 1.482878279498389]
for party, sd in zip(PARTIES, FEDERAL_NATIONAL_DAY_SD):
    SPECS.append(('National votes',f'NATIONAL_SD_{party}_PP',sd,'primary pp SD',
                  'Provisional independent party error before projecting all six shares to a non-negative total of 100; not an empirically fitted polling covariance.',0,15))


def defaults():
    return {spec[1]:spec[2] for spec in SPECS}


def parameter_table(values=None):
    values = defaults() if values is None else values
    return pd.DataFrame([{'Section':s,'Parameter':p,'Value':values[p],'Units':u,'Explanation':e}
                         for s,p,_,u,e,_,_ in SPECS])


def validate(values):
    unknown = set(values)-set(defaults())
    if unknown:
        raise ValueError('Unknown FORECAST PARAMS: '+', '.join(sorted(unknown)))
    result = defaults()
    result.update(values)
    for _, key, _, _, _, low, high in SPECS:
        if key == "MRP_SOURCE_FILE":
            name = result[key]
            if not isinstance(name, str) or Path(name).name != name or not name.endswith(".csv"):
                raise ValueError("MRP_SOURCE_FILE must be a CSV filename in data/raw")
            continue
        if key == "MRP_PARTIES":
            from .mrp import selected
            result[key] = ",".join(selected(str(result[key])))
            continue
        try:
            value = float(result[key])
        except (TypeError, ValueError) as exc:
            raise ValueError(f'{key} must be numeric') from exc
        if not math.isfinite(value) or not low <= value <= high:
            raise ValueError(f'{key} must be between {low} and {high}')
        if key in ('SIMULATIONS','SEED','ORIGIN_TRACKING','UNCERTAINTY_MODEL','NATIONAL_TAIL_DF'):
            if value != int(value):
                raise ValueError(f'{key} must be an integer')
            value = int(value)
        if key == 'NATIONAL_TAIL_DF' and 0 < value < 3:
            raise ValueError('NATIONAL_TAIL_DF must be zero or at least 3')
        result[key] = value
    return result


def load_forecast_params(path=None):
    path = Path(path) if path else RAW_DIR/'FORECAST PARAMS.csv'
    if not path.exists():
        return defaults(), 'Provisional built-in defaults (FORECAST PARAMS file missing)'
    raw = pd.read_csv(path)
    if not {'Parameter','Value'}.issubset(raw.columns):
        raise ValueError('FORECAST PARAMS needs Parameter and Value columns')
    raw = raw.dropna(subset=['Parameter'])
    raw['Parameter'] = raw.Parameter.astype(str).str.strip()
    raw = raw[raw.Parameter.ne('')]
    if raw.Parameter.duplicated().any():
        raise ValueError('Duplicate FORECAST PARAMS parameter')
    missing = set(defaults())-set(raw.Parameter)
    required_missing = missing - {'MRP_WEIGHT','MRP_SOURCE_FILE','MRP_PARTIES','ON_GEOGRAPHY_B', 'ORIGIN_TRACKING', 'UNCERTAINTY_MODEL', 'POLL_HORIZON_MONTHS', 'PARCEL_LATENT_LOG_SD', 'PARCEL_ENDPOINT_LOG_SD', 'ON_GEOGRAPHY_SD', 'GREENS_ON_FINAL_SD', 'COALITION_JUNIOR_SD','NATIONAL_TAIL_DF','IND_WAVE_SD_PP','EMPIRICAL_SEAT_SPREAD_FACTOR','EMPIRICAL_CORRELATED_SPREAD_FACTOR','RETIREMENT_EFFECT_SD_PP','SOPHOMORE_EFFECT_SD_PP'}
    if required_missing:
        raise ValueError('Missing FORECAST PARAMS: '+', '.join(sorted(required_missing)))
    source = 'Loaded FORECAST PARAMS (provisional uncertainty settings)'
    if 'ON_GEOGRAPHY_B' in missing:
        source += f'. ON_GEOGRAPHY_B missing; using the release default ({DEFAULT_ON_GEOGRAPHY_B:g}).'
    values = dict(zip(raw.Parameter,raw.Value))
    if "UNCERTAINTY_MODEL" in missing:
        values.update({key:value for key,value in defaults().items() if "_SD" in key})
        source += " Using fitted release widths because this tab has no uncertainty model version."
    return validate(values), source
