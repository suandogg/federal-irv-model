"""Opening defaults for the testing app: latest poll aggregate and months to the election.

POLL_AGGREGATE.csv is synced from the POLL AGGREGATE tab of the testing Sheet (read-only). The
summary block in columns A:B gives the aggregate by party and the as-of date. If the file is
missing or invalid, the caller's fallback primaries are used. These set only what the pages open
with; release runs take their primaries from the website's poll pipeline.
"""
import csv
from datetime import date
from pathlib import Path

from .constants import PARTIES

ELECTION_ASSUMED = date(2028, 5, 15)  # Callum, 17 Dec 2026: "May 2028"; mid-month used.
LABELS = {'Labor': 'ALP', 'Coalition': 'LNP', 'Greens': 'GRN', 'One Nation': 'ON',
          'Independents': 'IND', 'Others': 'OTH'}
FILE = Path(__file__).resolve().parents[1] / 'data' / 'raw' / 'POLL_AGGREGATE.csv'


def load_poll_aggregate(path=FILE):
    """Return ({party: share}, as_of) from the Sheet summary block, or (None, None)."""
    try:
        with open(path, newline='', encoding='utf-8-sig') as handle:
            rows = list(csv.reader(handle))
    except OSError:
        return None, None
    shares, as_of = {}, None
    for row in rows:
        if len(row) < 2:
            continue
        label, value = row[0].strip(), row[1].strip()
        if label == 'As of':
            as_of = value or None
        elif label in LABELS:
            try:
                shares[LABELS[label]] = round(float(value.rstrip('%')), 2)
            except ValueError:
                return None, None
    if set(shares) != set(PARTIES) or not 98 <= sum(shares.values()) <= 102 \
            or min(shares.values()) < 0:
        return None, None
    return {p: shares[p] for p in PARTIES}, as_of


def default_primaries(fallback, path=FILE):
    shares, as_of = load_poll_aggregate(path)
    if shares is None:
        return dict(fallback), None
    return shares, as_of


def months_to_election(today=None, election=ELECTION_ASSUMED):
    """Months from today to the assumed election date, one decimal, never negative."""
    today = today or date.today()
    return max(0., round((election - today).days / 30.4375, 1))
