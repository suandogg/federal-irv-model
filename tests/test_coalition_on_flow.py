"""Coalition -> One Nation flow fixes (10 Dec 2026)."""
from SRC.loaders import load_coalition_on_flows
from SRC.origin_tracking import choose_route, load_routes


def test_hunter_route_no_longer_applies_to_coalition_votes_leaving_for_alp_on():
    routes = load_routes()
    assert ("SELF", "LNP", "ALP+ON") in routes            # still in the fitted file
    assert choose_route("LNP", "LNP", "ALP+ON", routes, True) is None
    assert choose_route("LNP", "LNP", "ALP+GRN+ON", routes, True) is None
    # Other Coalition routes are unchanged, e.g. Coalition votes leaving for Labor v Greens.
    assert choose_route("LNP", "LNP", "ALP+GRN", routes, True) == routes[("SELF", "LNP", "ALP+GRN")]


def test_coalition_on_spread_widened_for_on_final_fields():
    flows = load_coalition_on_flows()
    for party in ("LP", "NP", "LNP"):
        for field in ("ALP+ON", "ALP+GRN+ON"):
            centre, spread = flows[party][field]
            assert spread >= 0.15
