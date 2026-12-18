import runpy
from pathlib import Path

import streamlit as st


ROOT = Path(__file__).resolve().parent
st.set_page_config(page_title="Federal Election Model — testing", layout="wide")

from SRC.runtime_inputs import load_sync_status
from SRC.display_params import load_display_params
from SRC.presentation import apply_theme
from SRC.input_refresh import refresh_model_inputs

st.session_state['_current_sync_status'] = load_sync_status()
_differences = st.session_state['_current_sync_status'].get('repo_differences') or []
if _differences:
    st.sidebar.warning(
        'Google Sheet values differ from the committed model in: ' + ', '.join(_differences)
        + '. Results reflect these Sheet edits, not the validated release.'
    )
    for _tab, _detail in (st.session_state['_current_sync_status'].get('repo_difference_details') or {}).items():
        st.sidebar.caption(f'{_tab}: first difference at {_detail}')
display, display_warnings = load_display_params()
st.session_state['_display_settings'] = display
apply_theme(display)
for warning in display_warnings: st.sidebar.warning(warning)

labels = {'House':display['NAV_HOUSE'],'Forecast':display['NAV_FORECAST'],
          'Senate':display['NAV_SENATE'],'Dashboard':display['NAV_DASHBOARD'],'Preferences':'Preferences'}
from SRC.constants import DEFAULT_ALP_LOW_BASE_TAPER
from SRC.low_base_taper import SESSION_KEY as TAPER_KEY, LABEL as TAPER_LABEL, HELP as TAPER_HELP
st.session_state.setdefault(TAPER_KEY, DEFAULT_ALP_LOW_BASE_TAPER)
st.sidebar.checkbox(TAPER_LABEL, key=TAPER_KEY, help=TAPER_HELP)
from SRC.geography_trials import (GRN_SESSION_KEY, GRN_LABEL, GRN_HELP,
                                  EDU_SESSION_KEY, EDU_LABEL, EDU_HELP, SEN_SESSION_KEY, SEN_LABEL, SEN_HELP)
st.session_state.setdefault(GRN_SESSION_KEY, True)
st.session_state.setdefault(SEN_SESSION_KEY, True)
st.sidebar.checkbox(GRN_LABEL, key=GRN_SESSION_KEY, help=GRN_HELP)
st.sidebar.checkbox(EDU_LABEL, key=EDU_SESSION_KEY, help=EDU_HELP)
st.sidebar.checkbox(SEN_LABEL, key=SEN_SESSION_KEY, help=SEN_HELP)
from SRC.forecast_params import load_forecast_params
from SRC.mrp_toggle import (SESSION_KEY as MRP_KEY, WEIGHT_KEY as MRP_WEIGHT_KEY, LABEL as MRP_LABEL,
                            HELP as MRP_HELP, sheet_defaults as mrp_sheet_defaults)
try:
    _mrp_on, _mrp_weight = mrp_sheet_defaults(load_forecast_params()[0])
except ValueError:
    _mrp_on, _mrp_weight = True, 0.25
# Explicit widget defaults (no session_state seeding), so the box always opens at the interim weight.
if st.sidebar.checkbox(MRP_LABEL, value=_mrp_on, key=MRP_KEY, help=MRP_HELP):
    # Remember a custom weight across switching off and on (the widget's own state is dropped while hidden).
    st.session_state['_mrp_weight_last'] = st.sidebar.number_input(
        'MRP weight', min_value=0.05, max_value=1.0,
        value=float(st.session_state.get('_mrp_weight_last', _mrp_weight)),
        step=0.05, format='%.2f', key=MRP_WEIGHT_KEY,
        help='Share of the MRP seat pattern blended in. OTM-027 interim: 0.25.')

view = st.segmented_control('Model view',options=list(labels),format_func=labels.get,
                            default='House',key='model_view') or 'House'
if view in ('Senate','Dashboard'):
    if st.sidebar.button('Refresh Google Sheet inputs'):
        refresh_model_inputs(); st.rerun()
    status=st.session_state['_current_sync_status']
    st.sidebar.caption(status['message'] if status.get('synced') else 'Using committed CSV inputs: '+status['message'])

scripts = {
    "House": "house_app.py",
    "Forecast": "forecast_app.py",
    "Senate": "senate_app.py",
    "Dashboard": "dashboard_app.py",
    "Preferences": "preferences_app.py",
}
runpy.run_path(str(ROOT / scripts[view]), run_name=f"__{view.lower()}_view__")
