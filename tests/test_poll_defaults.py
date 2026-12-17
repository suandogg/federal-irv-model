from datetime import date
from SRC.poll_defaults import load_poll_aggregate, default_primaries, months_to_election, FILE

FALLBACK = {"ALP": 34.56, "LNP": 31.82, "GRN": 12.2, "ON": 6.4, "IND": 7.27, "OTH": 7.75}


def test_committed_aggregate_parses():
    shares, as_of = load_poll_aggregate()
    assert shares is not None and as_of
    assert abs(sum(shares.values()) - 100) < 2


def test_full_tab_layout_parses(tmp_path):
    # The synced tab has working columns H:Z beside the summary block.
    path = tmp_path / "p.csv"
    path.write_text("Federal poll aggregate,,,,,,,Poll ID\n,,,,,,,x\nAs of,17 Dec 2026,,,,,,y\n"
                    "Party,Aggregate (%)\nLabor,25.25,,,,,,z\nCoalition,23.99\nGreens,13.94\n"
                    "One Nation,26.12\nIndependents,4.67\nOthers,6.02\nTotal,100.00\n")
    shares, as_of = load_poll_aggregate(path)
    assert shares["ON"] == 26.12 and as_of == "17 Dec 2026"


def test_fallback_when_missing_or_invalid(tmp_path):
    assert default_primaries(FALLBACK, tmp_path / "none.csv") == (FALLBACK, None)
    bad = tmp_path / "bad.csv"
    bad.write_text("Labor,25\nCoalition,24\n")
    assert default_primaries(FALLBACK, bad) == (FALLBACK, None)


def test_months_to_election():
    assert months_to_election(date(2026, 12, 17)) == 16.9
    assert months_to_election(date(2028, 6, 1)) == 0
