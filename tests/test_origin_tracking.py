from pytest import approx

from SRC.origin_tracking import move_parcels


def test_candidate_parcels_keep_identity_and_mass_for_mixed_holders():
    piles = {"OTH:1": {"OTH:1": .2, "IND:2": .1}, "ALP": {"ALP": .3}, "ON": {"ON": .4}}
    fitted = {("OTH","IND","ALP+ON"): ({"ALP":0,"ON":1},"latent",12)}
    moves, trace = move_parcels(piles, "OTH:1", ("ALP","ON"), {"ALP":.5,"ON":.5},
                               fitted, trace=True)
    assert dict(moves) == approx({"ALP":.125,"ON":.175})
    assert sum(sum(pile.values()) for pile in piles.values()) == approx(1)
    assert piles["ALP"]["IND:2"] == approx(.025)
    assert sum(row["mass"] for row in trace if row["origin"] == "IND:2") == approx(.1)
    assert {row["identification"] for row in trace} == {"holder_prior","latent"}


def test_targeting_observed_aggregate_preserves_both_sets_of_margins():
    piles = {"OTH:1": {"OTH:1": .2, "IND:2": .1}, "ALP": {}, "ON": {}}
    fitted = {("OTH","IND","ALP+ON"): ({"ALP":0,"ON":1},"latent",12)}
    moves, trace = move_parcels(piles, "OTH:1", ("ALP","ON"), {"ALP":.7,"ON":.3},
                               fitted, anchor=True, trace=True)
    assert dict(moves) == approx({"ALP":.21,"ON":.09})
    assert all(row["observed_aggregate"] for row in trace)
    assert sum(row["mass"] for row in trace if row["origin"] == "IND:2") == approx(.1)
