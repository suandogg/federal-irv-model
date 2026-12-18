"""Conditional House simulations through the production federal engines."""
import copy
import hashlib
import pickle
from pathlib import Path
from datetime import datetime, timezone
import numpy as np
import pandas as pd
from .constants import PARTIES
from .forecast_params import validate
from .forecast_parallel import ordered_counts
from .irv import apply_statewide_primary_adjustment, run_irv_all
from .candidate_irv import prospective_coalition_party, run_candidate_irv_all
from .uncertainty import geography_shock, independent_wave, national_draw, national_tail, profile
from .low_base_taper import error_scale, validate_config as validate_taper


def engine_source_hash():
    root = Path(__file__).resolve().parent
    files = list(root.glob("*.py"))
    raw = root.parent/"data/raw"
    files.extend(path for path in (raw/"NATIONAL_ERROR_MODEL.json",raw/"GEOGRAPHY_ERROR_MODEL.json",raw/"INDEPENDENT_WAVE_MODEL.json") if path.is_file())
    files.extend(p for p in (root.parent/"data/derived").glob("ORIGIN_*.csv"))
    return hashlib.sha256(b"".join(path.name.encode()+path.read_bytes() for path in sorted(files))).hexdigest()


def fingerprint(*inputs):
    return hashlib.sha256(pickle.dumps((engine_source_hash(),inputs),protocol=4)).hexdigest()


def uncertainty_profile(settings, multiplier):
    return validate({k:v*multiplier if '_SD' in k else v for k,v in settings.items()})


def count(seats, matrices, params, evidence, calibration=True):
    if params.get('origin_tracking') or float(params.get('scalars',{}).get('USE_CANDIDATE_LEVEL_IND_IRV',1)) >= .5:
        result = run_candidate_irv_all(seats,matrices,params,evidence,calibration)[0]
        if params.get('_record_stages'):
            result[[f'input_{party}' for party in PARTIES]] = seats[PARTIES].to_numpy()
        return result
    return run_irv_all(seats,matrices,params,calibration)[0]


def government_events(counts, house_size):
    majority = house_size//2+1
    joint = (counts.LNP+counts.ON>=majority)&(counts.LNP<majority)&(counts.ON<majority)
    events = {f'{p} majority':counts[p]>=majority for p in PARTIES}
    events.update({
        'ALP + GRN or IND arithmetic (ALP below majority)':(counts.ALP<majority)&((counts.ALP+counts.GRN>=majority)|(counts.ALP+counts.IND>=majority)),
        'LNP + ON arithmetic (LNP-led)':joint&(counts.LNP>counts.ON),
        'LNP + ON arithmetic (ON-led)':joint&(counts.ON>counts.LNP),
        'LNP + ON arithmetic (tied leadership)':joint&(counts.ON==counts.LNP),
        'Hung parliament':counts[PARTIES].max(axis=1)<majority,
        'Any party majority':counts[PARTIES].max(axis=1)>=majority,
        'Neither ALP+GRN nor LNP+ON reaches majority':(counts.ALP+counts.GRN<majority)&(counts.LNP+counts.ON<majority),
    })
    return events


def simplex(values, total=100.0):
    """Euclidean projection onto the non-negative simplex."""
    x = np.asarray(values,dtype=float)
    if not np.isfinite(x).all():
        raise ValueError('Primary shares must be finite')
    order = np.sort(x)[::-1]
    cumulative = np.cumsum(order)-total
    support = np.nonzero(order-cumulative/np.arange(1,len(x)+1)>0)[0]
    threshold = cumulative[support[-1]]/(support[-1]+1)
    return np.maximum(x-threshold,0)


def draw_targets(targets, settings, rng, tail_rng=None):
    centre = np.array([float(targets[p]) for p in PARTIES])
    if not np.isfinite(centre).all() or (centre<0).any() or centre.sum()<=0:
        raise ValueError('Central primaries must be finite, non-negative and have a positive total')
    centre = centre/centre.sum()*100
    sd = np.array([settings[f'NATIONAL_SD_{p}_PP'] for p in PARTIES])
    if not sd.any():
        return dict(zip(PARTIES,centre))
    noise = rng.normal(size=len(PARTIES))
    draw = (national_draw(centre,settings,national_tail(noise,settings.get("NATIONAL_TAIL_DF",0),
                                                       rng if tail_rng is None else tail_rng)) if settings.get("UNCERTAINTY_MODEL")
            else simplex(centre+noise*sd))
    return dict(zip(PARTIES,draw))


def perturb_local_primaries(adjusted, settings, rng, *, concentration_rng=None, structured_rng=None, concentration_width=0,
                            low_base_taper=None, geography_rng=None, ind_wave=0):
    if not any((settings['REGION_PRIMARY_SD_PP'], settings['SEAT_PRIMARY_SD_PP'], concentration_width, ind_wave)):
        return adjusted.copy()
    base = adjusted[PARTIES].to_numpy(dtype=float)
    if (base<0).any() or not np.isfinite(base).all():
        raise ValueError('Invalid central seat primaries')
    rows = base.sum(axis=1)
    columns = base.sum(axis=0)
    # Opt-in: scale the taper party's additive local error by min(1, share / K).
    # Random draws are consumed exactly as before, so paired runs stay comparable.
    taper_column = PARTIES.index(low_base_taper['party']) if low_base_taper else None
    taper_scale = error_scale(base[:, taper_column], low_base_taper) if low_base_taper else None
    region_names = sorted(adjusted.state.unique())
    standard_regional = {region:rng.normal(size=len(PARTIES)) for region in region_names}
    regional = {region:noise*settings['REGION_PRIMARY_SD_PP']/100 for region,noise in standard_regional.items()}
    if concentration_rng is None:
        shock = np.array([regional[region] for region in adjusted.state])
    else:
        # Replace state shocks with a national concentration shock per party.
        # Standardise each party's geography over its positive-support seats.
        # Keep the main RNG's draw sequence identical across trial modes.
        support = base > 0
        supported_seats = support.sum(axis=0).clip(min=1)
        mean = base.sum(axis=0) / supported_seats
        centred = np.where(support, base - mean, 0)
        spread = np.sqrt((centred ** 2).sum(axis=0) / supported_seats)
        pattern = np.divide(centred, spread, out=np.zeros_like(base), where=spread > 1e-12)
        concentration = concentration_rng.normal(0, settings['REGION_PRIMARY_SD_PP'] / 100, len(PARTIES))
        shock = pattern * concentration
    local = rng.normal(size=base.shape)
    shock += local*settings['SEAT_PRIMARY_SD_PP']/100
    if settings.get("UNCERTAINTY_MODEL") and concentration_rng is None and structured_rng is None:
        shock = geography_shock(adjusted,settings,standard_regional,local,
                                geography_rng if geography_rng is not None else copy.deepcopy(rng))
    if low_base_taper and structured_rng is None:
        shock[:, taper_column] *= taper_scale
    if structured_rng is not None:
        # Share regional variance across states and seat classes within each state.
        groups = list(zip(adjusted.state, adjusted.classification.fillna('').astype(str)))
        group_sd = settings['REGION_PRIMARY_SD_PP'] / (100 * np.sqrt(2))
        group_shocks = {
            group: structured_rng.normal(0, group_sd, len(PARTIES))
            for group in sorted(set(groups))
        }
        shock = np.array([regional[state] / np.sqrt(2) + group_shocks[group]
                          for state, group in zip(adjusted.state, groups)])
        shock += structured_rng.normal(0, settings['SEAT_PRIMARY_SD_PP'] / 100, base.shape)
        if low_base_taper:
            # The concentration term below is already proportional to share; leave it untapered.
            shock[:, taper_column] *= taper_scale
        for index, coefficient in enumerate(structured_rng.normal(0, concentration_width, len(PARTIES))):
            active = base[:, index] > 0
            log_strength = np.log(base[active, index])
            if len(log_strength) < 2 or log_strength.std() <= 1e-12:
                continue
            power_delta = np.tanh(coefficient / log_strength.std())
            shock[active, index] += base[active, index] * np.expm1(
                power_delta * (log_strength - log_strength.mean())
            )
    if ind_wave:
        wave = profile("INDEPENDENT_WAVE_MODEL.json")
        shock += independent_wave(base,adjusted.classification,
                                  [wave["rank"].get(key,.5) for key in adjusted.division_key],
                                  ind_wave,wave["class_weight"])
    perturbed = np.where(base>0, np.maximum(base+shock,1e-12),0)
    # Raking preserves the current draw's column totals and every seat total.
    # This does not turn the calculator's equal-seat primary convention into
    # a new turnout-weighted model. Structural zero candidates remain zero.
    for _ in range(2000):
        perturbed *= np.divide(columns,perturbed.sum(axis=0),out=np.zeros_like(columns),where=columns>0)
        perturbed *= (rows/perturbed.sum(axis=1))[:,None]
        if np.max(np.abs(perturbed.sum(axis=0)-columns))<1e-9:
            break
    else:
        raise ValueError('Local primary balancing did not converge; no partial forecast published')
    out = adjusted.copy()
    out[PARTIES] = perturbed
    return out



def sample_structure(draw_params, settings, structural_rng, evidence):
    if settings["UNCERTAINTY_MODEL"]:
        b_z, green_z, junior_z = structural_rng.normal(size=3)
        b_sd = settings["ON_GEOGRAPHY_SD"]
        greens_sd = settings["GREENS_ON_FINAL_SD"]
        junior_sd = settings["COALITION_JUNIOR_SD"]
        if b_sd:
            centre = settings["ON_GEOGRAPHY_B"]
            draw_params["on_geography_b"] = float(np.clip(centre+b_z*b_sd,
                                                           max(0, centre-.14),min(2, centre+.14)))
        if greens_sd and draw_params.get("greens_on_final") is not None:
            draw_params["greens_on_final"] = float(np.clip(
                draw_params["greens_on_final"]+green_z*greens_sd,0,.2010647261954033))
        if junior_sd and evidence.get("default_junior_share") is not None:
            draw_params["_default_junior_share"] = float(np.clip(
                evidence["default_junior_share"]+junior_z*junior_sd,0,.5))


def sample_preferences(settings, rng, classes, sparse_pool_width=None):
    return {
        'settings':settings,
        'parcel_widths':{kind:settings[f'PARCEL_{kind.upper()}_LOG_SD'] for kind in ('latent','endpoint')},
        'sparse_pool_width':sparse_pool_width,
        'origin':{p:dict(zip(PARTIES,rng.normal(size=len(PARTIES)))) for p in PARTIES},
        'class_on':{c:float(rng.normal()) for c in classes},
    } if sparse_pool_width or any(settings[k] for k in settings if k.startswith(('PREF_','PARCEL_'))) else None

def run_forecast(seats, matrices, params, pvi, baseline_results, baseline_primary,
                 evidence, targets, settings, calibration=True, progress=None, sync_status=None,
                 *, concentration_trial=False, structured_width=None, workers=1, sparse_pool_width=None, observe_count=None, restore_turnout=False):
    settings = validate(settings)
    from .mrp import prepare, rake, apply_pattern
    from .irv import calibration_weights
    config, release = prepare(settings, seats) if settings["MRP_WEIGHT"] else (None, None)
    weighted = bool(config) or restore_turnout
    weights = calibration_weights(seats)
    # The draw settings override any deterministic calculator setting.
    params = dict(params)
    params.pop("mrp_settings", None)
    if isinstance(workers,bool) or not isinstance(workers,int) or workers<1:
        raise ValueError("workers must be a positive integer")
    for name, width in [('Concentration', structured_width), ('Sparse pool', sparse_pool_width)]:
        if width is not None and (not np.isfinite(width) or not 0 <= width <= 1):
            raise ValueError(f'{name} width must be between 0 and 1')
    if concentration_trial and structured_width is not None:
        raise ValueError('Select only one geographic concentration mode')
    keys = seats.division_key.astype(str).tolist()
    if not keys or len(set(keys)) != len(keys) or seats.state.isna().any():
        raise ValueError('House roster must have unique division keys and known states')
    if set(keys)-set(matrices):
        raise ValueError('Missing preference matrices for House roster')
    low_base_taper = params.get('low_base_taper')
    if low_base_taper is not None:
        validate_taper(low_base_taper)
    rng = np.random.default_rng(settings['SEED'])
    concentration_rng = (
        np.random.default_rng(np.random.SeedSequence([settings['SEED'], 1]))
        if concentration_trial else None
    )
    structured_rng = (
        np.random.default_rng(np.random.SeedSequence([settings['SEED'], 2]))
        if structured_width is not None else None
    )
    wave_rng = np.random.default_rng(np.random.SeedSequence([settings["SEED"], 10]))
    tail_rng = np.random.default_rng(np.random.SeedSequence([settings["SEED"], 9]))
    structural_rng = np.random.default_rng(np.random.SeedSequence([settings["SEED"], 7]))
    geography_rng = np.random.default_rng(np.random.SeedSequence([settings["SEED"], 6]))
    roster_rng = np.random.default_rng(np.random.SeedSequence([settings['SEED'], 3]))
    coalition_on_rng = np.random.default_rng(np.random.SeedSequence([settings["SEED"], 4]))
    # A separate stream, so adding candidate effects leaves every other draw unchanged.
    candidate_rng = np.random.default_rng(np.random.SeedSequence([settings["SEED"], 11]))
    draw_roster = any(value for key, value in settings.items() if "_SD" in key)
    roster = [
        (row.division_key, row.second_coalition_probability)
        for row in seats.itertuples()
        if getattr(row, "second_coalition_status", "") in {"likely", "possible"}
        and (len(records := [record for record in evidence.get("roster", {}).get(row.division_key, [])
                            if record["category"] == "LNP"]) > 1
             or prospective_coalition_party(records, getattr(row, "second_coalition_party", None), row.state))
    ]
    seat_classes = sorted(set(seats.classification.fillna("").astype(str)))
    winners, margins, two_pp, counts, primaries = [], [], [], [], []
    primary_draws = []
    runners_up = []
    def prepared_draws():
        for _ in range(settings['SIMULATIONS']):
            national = draw_targets(targets,settings,rng,tail_rng)
            draw_params = dict(params)
            if draw_roster:
                draw_params["_coalition_on_z"] = coalition_on_rng.normal()
                draw_params["_second_coalition_draw"] = {
                    key: roster_rng.random() < probability for key, probability in roster
                }
            draw_params["on_geography_b"] = settings["ON_GEOGRAPHY_B"]
            for key, setting in (("retirement_penalty_pp", "RETIREMENT_EFFECT_SD_PP"),
                                 ("sophomore_bonus_pp", "SOPHOMORE_EFFECT_SD_PP")):
                shock = candidate_rng.normal()
                if settings[setting] > 0 and key in params:
                    draw_params[key] = float(np.clip(params[key] + shock * settings[setting], 0, 10))
            sample_structure(draw_params, settings, structural_rng, evidence)
            draw_params["origin_tracking"] = settings["ORIGIN_TRACKING"]
            draw_params["_origin_trace"] = False
            draw_params["_forecast_shocks"] = sample_preferences(settings,rng,seat_classes,sparse_pool_width)
            adjusted = apply_statewide_primary_adjustment(seats,national,pvi,params=draw_params,
                        baseline_results_by_seat=baseline_results,baseline_primary_by_state=baseline_primary)
            centre = adjusted
            adjusted = perturb_local_primaries(
                adjusted, settings, rng, concentration_rng=concentration_rng,
                structured_rng=structured_rng, concentration_width=structured_width or 0,
                low_base_taper=low_base_taper, geography_rng=geography_rng,
                ind_wave=wave_rng.normal()*settings["IND_WAVE_SD_PP"] if settings["UNCERTAINTY_MODEL"] else 0,
            )
            if weighted:
                adjusted[PARTIES] = rake(centre[PARTIES].to_numpy(), adjusted[PARTIES].to_numpy(), weights)
                from .candidate_irv import prepare_roster_primaries
                adjusted = prepare_roster_primaries(adjusted, draw_params, evidence, weights)
                if config:
                    adjusted = apply_pattern(centre, config, weights, shocked=adjusted)
                target = np.array([national[p] for p in PARTIES])/100
                if np.max(abs(weights @ adjusted[PARTIES].to_numpy() - target)) > 1e-7:
                    raise ValueError("MRP national target mismatch")
            values = adjusted[PARTIES].to_numpy()
            if not np.isfinite(values).all() or (values<0).any() or not np.allclose(values.sum(axis=1),1):
                raise ValueError('Invalid simulated primaries')
            yield national,adjusted,draw_params

    prepared = prepared_draws()
    for draw,(national,result) in enumerate(ordered_counts(
            prepared,matrices,params,evidence,calibration,workers)):
        primary_draws.append(result[[f"{party}_primary" for party in PARTIES]].to_numpy() * 100)
        if result.division_key.tolist()!=keys or not result.winner.isin(PARTIES).all():
            raise ValueError('Incomplete House draw; no partial results published')
        if observe_count is not None:
            observe_count(result)
        winners.append(result.winner.tolist())
        runners_up.append(result.runner_up.tolist())
        margins.append((result.winner_pct.to_numpy()-.5)*100)
        two_pp.append(result.ALP_2PP.to_numpy()*100)
        counts.append([int((result.winner==p).sum()) for p in PARTIES])
        primaries.append([national[p] for p in PARTIES])
        if progress: progress((draw+1)/settings['SIMULATIONS'])
    winners=np.array(winners); counts=pd.DataFrame(counts,columns=PARTIES)
    if not (counts.sum(axis=1)==len(keys)).all(): raise ValueError('Incomplete seat allocation')
    probabilities=seats[['division','division_key','state']].copy()
    for p in PARTIES:
        prob=(winners==p).mean(axis=0)
        probabilities[p+' win %']=prob*100
        probabilities[p+' MCSE pp']=100*np.sqrt(prob*(1-prob)/len(winners))
    finalist_records = []
    for key, seat_winners, seat_runners in zip(keys, winners.T, np.asarray(runners_up).T):
        pairs = pd.DataFrame({'winner': seat_winners, 'runner_up': seat_runners})
        pairs['final_pair'] = [
            '+'.join(sorted(filter(None, (winner, runner))))
            for winner, runner in zip(seat_winners, seat_runners)
        ]
        for pair, draws in pairs.groupby('final_pair', sort=True):
            for party, appearances in draws.winner.value_counts().items():
                finalist_records.append({
                    'division_key': key,
                    'final_pair': pair,
                    'winner': party,
                    'pair_draws': len(draws),
                    'pair_probability_pct': 100 * len(draws) / len(seat_winners),
                    'wins': appearances,
                    'win_given_pair_pct': 100 * appearances / len(draws),
                })
    probabilities['Median winning margin pp']=np.median(margins,axis=0)
    probabilities['Median ALP 2PP %']=np.median(two_pp,axis=0)
    probabilities['ALP–LNP 2PP SD (pp)'] = np.std(two_pp, axis=0)
    primary_sd = np.std(primary_draws, axis=0)
    for index, party in enumerate(PARTIES):
        probabilities[f'{party} primary SD (pp)'] = primary_sd[:, index]
    summary=pd.DataFrame({'Party':PARTIES,'Average':counts.mean().values,
        'Median':counts.quantile(.5,interpolation='nearest').values,
        'Lower':counts.quantile(settings['LOWER_QUANTILE'],interpolation='nearest').values,
        'Q25':counts.quantile(.25,interpolation='nearest').values,
        'Q75':counts.quantile(.75,interpolation='nearest').values,
        'Upper':counts.quantile(settings['UPPER_QUANTILE'],interpolation='nearest').values})
    events=pd.DataFrame([{'Event':label,'Probability %':float(event.mean()*100),
                         'MCSE pp':float(100*np.sqrt(event.mean()*(1-event.mean())/len(counts)))}
                        for label,event in government_events(counts,len(keys)).items()])
    return dict(summary=summary,events=events,seats=probabilities,counts=counts,
        finalist_pairs=pd.DataFrame(finalist_records),
        primaries=pd.DataFrame(primaries,columns=PARTIES),winners=pd.DataFrame(winners,columns=keys),
        manifest={'timestamp_utc':datetime.now(timezone.utc).isoformat(),'source_hash':engine_source_hash(),
                  'mrp_release':release,'restore_turnout':weighted,
                  'fingerprint':fingerprint(release,weighted,seats,matrices,params,pvi,baseline_results,baseline_primary,evidence,targets,settings,calibration,concentration_trial,structured_width,sparse_pool_width),
                  'targets':targets,'settings':settings,'model_params':params,'house_size':len(keys),
                  'majority':len(keys)//2+1,'calibration':calibration,'sync_status':sync_status,
                  'geography_mode': ('bounded concentration and state/class blend' if structured_rng is not None
                                     else 'concentration trial' if concentration_trial else
                                     'fitted state, class and seat shocks' if settings['UNCERTAINTY_MODEL'] else 'legacy state shocks'),
                  'structured_concentration_width': structured_width,
                  'sparse_pool_log_sd': sparse_pool_width,
                  'low_base_taper': low_base_taper,
                  'mean_division_2pp_sd_pp': float(probabilities['ALP–LNP 2PP SD (pp)'].mean()),
                  'method':'Federal production primary builder and full candidate-aware IRV; equal-seat aggregation',
                  'caveats':['Conditional on entered polling or scenario primaries and the selected horizon',
                             'Structural zeros preserved relative to each production primary draw',
                             'Events overlap; independent support is not predicted; LNP groups Liberals and Nationals',
                             'National composition and local balancing can shift average shares',
                             'High-support One Nation uncertainty includes an explicit assumption',
                             'Zero simulated wins does not imply impossibility']})
