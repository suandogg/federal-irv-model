"""Taper for Labor's low-baseline divisions. All shares here are fractions.

On by default since 11 December 2026 (owner approval; load_params() adds the config, see
DEFAULT_ALP_LOW_BASE_TAPER). Without a config every caller keeps the additive method exactly.
The swing taper replaces target + a × PVI, which falls to zero in Indi once the
national ALP target is below about 25.7%. The error taper scales simulated local
error, which is otherwise the same number of points in a 2% seat as in a 45% seat.
Neither is a floor.

Ported from the Victorian October-testing switch (7 November 2026). K = 0.30 is
a judgement carried over from that review, not fitted. The 8 November federal AEC
2007–2025 comparison found it reduced the low-seat bias of additive swing in the
2010 and 2013 Labor falls; see analysis/alp_low_base_taper_2026_11_08.
Divisions whose baseline share is at or above K keep the full additive swing.

Since 13 December 2026 the swing taper applies only when Labor's national target is
below its baseline (a Labor fall). The AEC backtest supports it in the 2010, 2013,
2019 and 2022 falls and finds it slightly worse in the 2016 and 2025 gains, so a
gain keeps the full additive swing. The error taper is unchanged: it limits
absolute noise in low-Labor divisions whichever way the swing goes.
"""
import numpy as np

# 2025 national ALP primary; used only when the National baseline row is absent.
FALLBACK_BASE_SHARE = .3456
DEFAULT_K = .30
SESSION_KEY = 'alp_low_base_taper'
LABEL = 'Labor low-baseline taper'
HELP = ('Tapers Labor swing (only when Labor’s national vote is falling) and simulated '
        'local error in divisions where Labor’s baseline is below 30%. Applies to House, '
        'Forecast and Dashboard. On by default (approved 11 Dec 2026; falls only since '
        '13 Dec 2026). No floor.')


def load_taper_config(baseline_primary_by_state=None, k=DEFAULT_K):
    national = (baseline_primary_by_state or {}).get('National', {})
    base = float(national['ALP'])/100 if national.get('ALP') else FALLBACK_BASE_SHARE
    return validate_config(dict(party='ALP', base_share=base, k=float(k)))


def validate_config(config):
    if not isinstance(config, dict) or set(config) != {'party', 'base_share', 'k'}:
        raise ValueError('Unknown low-baseline taper configuration')
    if config['party'] != 'ALP':
        raise ValueError('The low-baseline taper is only reviewed for ALP')
    if not 0 < config['base_share'] < 1 or not 0 < config['k'] <= 1:
        raise ValueError('Low-baseline taper shares must be fractions')
    return config


def tapered_primary(pvi, target, config, strength=1.0):
    """Provisional share before the zero clip: the swing shrinks as the baseline falls.

    With the taper factor at 1 this equals target + strength × PVI exactly. When the
    target is at or above the baseline (a Labor gain) the factor is 1 everywhere.
    """
    base = config['base_share']+strength*pvi
    swing = target-config['base_share']
    # Taper the swing only in a Labor fall; a gain keeps the additive swing (13 Dec 2026).
    factor = np.where(np.asarray(swing) < 0, np.minimum(1, np.maximum(base, 0)/config['k']), 1.0)
    result = base+swing*factor
    return float(result) if np.ndim(result) == 0 else result


def error_scale(shares, config):
    """Multiplier on local primary error for the taper party's division shares."""
    return np.minimum(1, np.maximum(shares, 0)/config['k'])


def with_taper(params, enabled, baseline_primary_by_state=None):
    """Return params with the taper on or off; never mutates the input."""
    if not enabled:
        if "low_base_taper" not in params:
            return params
        return {key: value for key, value in params.items() if key != "low_base_taper"}
    return dict(params, low_base_taper=load_taper_config(baseline_primary_by_state))
