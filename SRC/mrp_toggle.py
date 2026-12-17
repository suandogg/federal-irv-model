"""Session switch for the MRP geography blend (OTM-027).

The FORECAST PARAMS Sheet value of MRP_WEIGHT stays the release setting. This switch only changes the
current app session, so it never writes to the Sheet. Default: on if the Sheet weight is above zero,
otherwise off. When switched on with a zero Sheet weight, the interim weight 0.25 (OTM-027) is offered.
Applies to the House calculator, Forecast and Dashboard pages.
"""
SESSION_KEY = 'mrp_blend_on'
WEIGHT_KEY = 'mrp_blend_weight'
INTERIM_WEIGHT = 0.25
LABEL = 'MRP geography blend'
HELP = ('Blends the latest validated MRP release into Labor, Coalition and Greens seat primaries '
        '(One Nation and independents unchanged), then restores the national targets. '
        'Session only: the release setting is MRP_WEIGHT in FORECAST PARAMS (OTM-027 interim 0.25).')


def sheet_defaults(settings):
    weight = float(settings.get('MRP_WEIGHT') or 0)
    return weight > 0, (weight if weight > 0 else INTERIM_WEIGHT)


def session_weight(state, settings):
    """Weight for this session: 0 when the switch is off."""
    on, default = sheet_defaults(settings)
    if not state.get(SESSION_KEY, on):
        return 0.
    return float(state.get(WEIGHT_KEY, default))


def with_mrp_settings(settings, weight):
    return dict(settings, MRP_WEIGHT=float(weight))


def with_mrp_params(params, weight, settings):
    """Return params with the calculator's MRP blend on or off; never mutates the input."""
    out = dict(params)
    out.pop('mrp_settings', None)
    if weight > 0:
        out['mrp_settings'] = {'MRP_WEIGHT': float(weight),
                               'MRP_SOURCE_FILE': settings['MRP_SOURCE_FILE'],
                               'MRP_PARTIES': settings['MRP_PARTIES']}
    return out
