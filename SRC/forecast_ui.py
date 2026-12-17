import json
from pathlib import Path
import altair as alt
import pandas as pd
import streamlit as st
from .constants import PARTIES, PARTY_COLOURS
from .forecast_params import load_forecast_params, parameter_table
from .forecast_engine import fingerprint, run_forecast, uncertainty_profile
from .candidate_irv import load_candidate_irv_evidence
from .constants import DEFAULT_ALP_LOW_BASE_TAPER
from .low_base_taper import SESSION_KEY as TAPER_KEY, with_taper
from .geography_trials import GRN_SESSION_KEY, EDU_SESSION_KEY, SEN_SESSION_KEY, with_trials
from .live_sheet_sync import sync_inputs_from_google_sheet
from .input_refresh import refresh_model_inputs
from .loaders import (load_seat_metadata,load_preference_matrices,load_params,
    load_partisan_vote_index,load_baseline_results_by_seat,load_baseline_primary_by_state)

DEFAULT_TARGETS = dict(zip(PARTIES,[34.56,31.82,12.2,6.4,7.27,7.75]))


from .display_params import load_display_params
from .presentation import table as render_table, party_summary, seat_intervals, event_bars, seat_histogram


def display_settings():
    settings,warnings=load_display_params()
    for warning in warnings: st.sidebar.warning(warning)
    return settings


@st.cache_data(show_spinner='Loading federal testing inputs')
def load_inputs():
    try: secrets=st.secrets.to_dict()
    except Exception: secrets={}
    status=st.session_state.get('_current_sync_status') or sync_inputs_from_google_sheet(secrets)
    seats=load_seat_metadata(); params=load_params()
    return (seats,load_preference_matrices(),params,load_partisan_vote_index(params),
            load_baseline_results_by_seat(),load_baseline_primary_by_state(),load_candidate_irv_evidence(),status)


def render_forecast():
    if st.sidebar.button('Refresh Google Sheet inputs'):
        refresh_model_inputs(); st.rerun()
    seats,matrices,params,pvi,baseline_results,baseline_primary,evidence,status=load_inputs()
    # params is part of the forecast fingerprint, so toggling clears stale results.
    params=with_taper(params,bool(st.session_state.get(TAPER_KEY,DEFAULT_ALP_LOW_BASE_TAPER)),baseline_primary)
    params=with_trials(params,bool(st.session_state.get(GRN_SESSION_KEY, True)),bool(st.session_state.get(EDU_SESSION_KEY)),bool(st.session_state.get(SEN_SESSION_KEY, True)))
    display=display_settings()
    st.title(display['FORECAST_TITLE'])
    st.warning('Conditional federal House scenario probabilities. See the calibration report for historical coverage and model limits.')
    st.caption(status['message'] if status.get('ok') and status.get('synced') else 'Using committed CSV inputs: '+status['message'])
    if status.get('errors') or status.get('skipped'): st.warning('Some live tabs unavailable; see input status below. Available local inputs retained.')
    from .poll_defaults import default_primaries, months_to_election
    opening, as_of = default_primaries(DEFAULT_TARGETS)
    st.caption(f'Opening primaries: POLL AGGREGATE as of {as_of}.' if as_of else 'Opening primaries: 2025 results (POLL AGGREGATE unavailable).')
    targets={}
    for col,party in zip(st.columns(len(PARTIES)),PARTIES):
        targets[party]=col.number_input(party,0.,100.,float(st.session_state.get('primary_'+party,opening[party])),.1,key='primary_'+party)
    if sum(targets.values())<=0: st.error('Enter a positive primary total.'); return
    st.caption(f'Primary total {sum(targets.values()):.2f}% (normalised to 100). {len(seats)} seats; majority {len(seats)//2+1}. LNP includes Liberals and Nationals.')
    calibration=st.checkbox('Apply supported-AEC calibration',True,key='forecast_calibration')
    try: settings,source=load_forecast_params()
    except ValueError as exc: st.error(str(exc)); return
    st.caption(source)
    from .mrp_toggle import session_weight, with_mrp_settings
    settings = with_mrp_settings(settings, session_weight(st.session_state, settings))
    if not settings["MRP_WEIGHT"]:
        st.caption("MRP geography blend is off.")
    draws_col, horizon_col = st.columns(2)
    settings["SIMULATIONS"] = int(draws_col.number_input(
        "Number of draws", min_value=50, max_value=5000, step=50,
        value=int(min(max(int(settings["SIMULATIONS"]), 50), 5000)), key="forecast_draw_count",
        help="Changes only how many simulations run. Inputs, settings and seed are unchanged. "
             "Roughly 2 minutes per 200 draws on the hosted app; published probabilities use 10,000 offline.",
    ))
    settings["POLL_HORIZON_MONTHS"] = horizon_col.number_input(
        "Months from polling to election",0.0,36.0,months_to_election(),1.0,
        help="Defaults to the months remaining until mid-May 2028. 0 = polling taken on election day. "
             "Larger values widen national uncertainty for opinion that can still change before polling day.",
    )
    if params.get('low_base_taper'):
        st.caption('Labor low-baseline taper is on (the default since 11 Dec 2026). Its swing taper applies only when Labor’s national vote is falling.')
    geography = st.selectbox(
        'Geographic uncertainty',
        ['Current state and seat shocks', 'Additive concentration trial',
         'Bounded concentration + structured geography (development)'],
    )
    options = {'concentration_trial': geography == 'Additive concentration trial'}
    if geography.startswith('Bounded'):
        options['structured_width'] = st.number_input('Common concentration input width', 0., 1., .30, .05)
        st.caption('Provisional state and within-state seat-class blend. The power is bounded between 0 and 2.')
    if st.checkbox('Trial wider preference uncertainty for pools with 1–3 donors'):
        options['sparse_pool_width'] = st.number_input('Sparse-pool log-weight SD', 0., 1., .25, .025)
    with st.expander('Settings, methodology and input status'):
        render_table(parameter_table(settings).astype({"Value":str}),hide_index=True)
        st.write('Edit column C in FORECAST PARAMS. PARAMS remains the central deterministic model. DISPLAY PARAMS changes presentation only. Refresh inputs after Sheet edits.')
        st.write('The federal uncertainty model uses correlated national primary shocks, state and seat-class variation, and heavy-tailed seat residuals. Raking preserves structural zeros. With MRP enabled, the final balance restores turnout-weighted national targets. Parcel routes and nationally shared structural quantities vary by draw.')
        st.write('Preference scales: exact-seat/candidate and perfect AEC evidence; pooled/projected/shrunk evidence; other matrix/ideology/assumed flows. Widths are not calibrated from sample sizes.')
        st.write('Government events overlap and are seat arithmetic. ALP support routes are OR-counted once; independents are not assumed to agree to support. Tied LNP–ON leadership is reported separately.')
        st.json(status); st.json(params)
    inputs=(seats,matrices,params,pvi,baseline_results,baseline_primary,evidence,targets,settings,calibration,status)
    release = None
    if settings["MRP_WEIGHT"]:
        from .mrp import prepare
        try:
            _, release = prepare(settings, seats)
        except (ValueError, OSError) as exc:
            st.error(f"Invalid MRP release: {exc}")
            return
        st.caption(f"MRP geography {settings['MRP_WEIGHT']:.0%} · {release['vendor']} · {release['release_date']} · {settings['MRP_PARTIES']}")
    signature=fingerprint(*inputs, options, release)
    if st.session_state.get('forecast_signature')!=signature:
        st.session_state.pop('forecast_result',None); st.session_state.pop('forecast_comparison',None)
    if st.button('Run House forecast',type='primary'):
        st.session_state.pop('forecast_result',None)
        st.session_state.pop('forecast_comparison',None)
        bar=st.progress(0.)
        try:
            result=run_forecast(*inputs[:9],calibration,bar.progress,status,
                                **options)
            st.session_state.forecast_result=result; st.session_state.forecast_signature=signature
        except Exception as exc: st.error(f'Forecast failed; no partial results published: {exc}')
        bar.empty()
    result=st.session_state.get('forecast_result')
    if result is None: st.info('Choose central primaries, then run the forecast.'); return
    parliament,seat_tab,details=st.tabs(['Parliament','Seat probabilities','Run details'])
    with parliament:
        st.metric('Mean division ALP–LNP 2PP SD', f"{result['manifest']['mean_division_2pp_sd_pp']:.2f} pp")
        st.caption('Average across divisions of the simulated forced ALP–LNP 2PP standard deviation.')
        summary=result['summary']
        if not display['SHOW_ZERO_SEAT_PARTIES']: summary=summary[summary.Upper>0]
        if display['SHOW_FORECAST_SEAT_TABLE'] or display['SEAT_CHART_MODE']=='table':
            render_table(party_summary(summary,display).style.format({'Average':'{:.2f}'}))
        st.caption('Unrounded averages total the House. Medians and interval endpoints are calculated separately and need not add to the House. Lower/upper quantiles follow FORECAST PARAMS.')
        for col,label,value in zip(st.columns(2),['House majority','Simulated elections'],[len(seats)//2+1,len(result['counts'])]):
            col.metric(label,value)
        if display['SEAT_CHART_MODE'] in ('intervals','both'):
            seat_intervals(result['summary'].rename(columns={'Lower':'Lower seats','Upper':'Upper seats','Q25':'25th percentile','Q75':'75th percentile','Median':'Median seats'}),display,len(seats))
            st.caption('Outer band: lower–upper interval. Inner band: middle 50%. Tick: median. Majority uses the House roster.')
        if display['SEAT_CHART_MODE'] in ('histogram','both'):
            seat_histogram(result['counts'],display,len(seats))
        if display['GOVERNMENT_CHART_MODE'] in ('table','both'):
            render_table(result['events'],probabilities=True)
        if display['GOVERNMENT_CHART_MODE'] in ('bars','both'):
            event_bars(result['events'].rename(columns={'Probability %':'Probability (%)'}),display)
        if st.button('Compare narrower / current / wider uncertainty'):
            try:
                profiles=[uncertainty_profile(settings,m) for m in [.5,1.5]]
                comparison=[]
                for label,profile in zip(['Narrower','Wider'],profiles):
                    bar=st.progress(0.,text=label)
                    alternative=run_forecast(seats,matrices,params,pvi,baseline_results,baseline_primary,evidence,targets,profile,calibration,bar.progress,status,
                                             **options)
                    comparison.append(alternative['summary'].assign(Profile=label)); bar.empty()
                comparison.append(result['summary'].assign(Profile='Current'))
                st.session_state.forecast_comparison=pd.concat(comparison,ignore_index=True)
            except Exception as exc: st.error(str(exc))
        if 'forecast_comparison' in st.session_state: render_table(st.session_state.forecast_comparison,hide_index=True)
    with seat_tab:
        table=result['seats']; selected=st.selectbox('Seat',table.division.tolist())
        render_table(table[table.division==selected],hide_index=True)
        if 'finalist_pairs' in result:
            selected_key = table.loc[table.division.eq(selected), 'division_key'].iloc[0]
            pairs = result['finalist_pairs']
            st.markdown('**Final pairs and wins given the pair**')
            st.caption('Pair frequency is the share of all draws. Conditional wins use only draws with that pair. Parties with zero wins are omitted.')
            render_table(pairs[pairs.division_key.eq(selected_key)].drop(columns='division_key'),
                         hide_index=True)
            st.download_button('Download finalist pair results', pairs.to_csv(index=False),
                               'forecast_finalist_pairs.csv', 'text/csv')
        if display['SHOW_FORECAST_SEAT_TABLE']:
            decimals=int(display['PROBABILITY_DECIMALS'])
            render_table(table,probabilities=True)
        st.caption('MCSE measures simulation noise only. Median winning margin is winner share above 50%, not the winner–runner-up gap. Zero wins does not mean impossible.')
    with details:
        render_table(result['primaries'].describe(percentiles=[.05,.25,.5,.75,.95]))
        st.json(result['manifest'])
        for key,label in [('seats','seat_probabilities'),('counts','party_seat_draws'),('primaries','national_primary_draws'),('winners','seat_winner_draws')]:
            st.download_button('Download '+label,result[key].to_csv(index=False),label+'.csv','text/csv')
        st.download_button('Download reproduction manifest',json.dumps(result['manifest'],indent=2,default=str),'forecast_manifest.json','application/json')


if __name__ != 'SRC.forecast_ui': render_forecast()
