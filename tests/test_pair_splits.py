from SRC.pair_splits import apply_route, apply_step, active, load_splits, rescale

SPLITS = (("GRN", "ALP", "ON", 0.895), ("ON", "LNP", "ALP", 0.7735))


def test_file_rows_are_the_two_decisions():
    assert {(o, a, b): s for o, a, b, s in load_splits()} == {("GRN", "ALP", "ON"): 0.895, ("ON", "LNP", "ALP"): 0.7735}


def test_rescale_keeps_pair_mass_and_other_recipients():
    w = {"ALP": .5, "ON": .2, "LNP": .3}
    out = rescale(w, "ALP", "ON", .895)
    assert abs(out["ALP"] + out["ON"] - .7) < 1e-12 and abs(out["ALP"] / .7 - .895) < 1e-12 and out["LNP"] == .3


def test_step_needs_both_parties_and_matching_origin():
    w = {"ALP": .6, "LNP": .4}
    assert apply_step(w, "GRN", ["ALP", "LNP"], SPLITS) == w          # One Nation absent
    assert apply_step(w, "IND", ["ALP", "LNP", "ON"], SPLITS) == w    # origin without a row
    out = apply_step({"ALP": .2, "LNP": .7, "GRN": .1}, "ON", ["ALP", "LNP", "GRN"], SPLITS)
    assert abs(out["LNP"] / (out["LNP"] + out["ALP"]) - .7735) < 1e-12 and out["GRN"] == .1


def test_route_exact_pair_is_direct_and_wider_fields_rescale():
    shares, status, n = apply_route(None, "GRN", "ALP+ON", SPLITS)
    assert abs(shares["ALP"] - .895) < 1e-12 and abs(shares["ON"] - .105) < 1e-12 and (status, n) == ("direct", 10**6)
    shares, status, n = apply_route(({"ALP": .3, "ON": .3, "LNP": .4}, "latent", 5), "GRN", "ALP+LNP+ON", SPLITS)
    assert abs(shares["ALP"] - .537) < 1e-12 and shares["LNP"] == .4 and (status, n) == ("latent", 5)
    assert apply_route(None, "GRN", "ALP+LNP", SPLITS) is None


def test_params_override_and_disable():
    assert active({"origin_pair_splits": []}) == ()
    assert active({"origin_pair_splits": [("ON", "LNP", "ALP", .9)]}) == (("ON", "LNP", "ALP", .9),)
    assert active({}) == load_splits()
