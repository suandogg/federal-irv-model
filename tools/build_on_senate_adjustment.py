"""Build data/raw/ON_SENATE_ADJUSTMENT_2025.csv: per-division factor that replaces the 2025 House ON geography within
each state with the 2025 Senate ON geography (removes House candidate-field effects; no fitted parameters).
factor = (division Senate ON share / state Senate ON share) / (division House ON share / state House ON share).
State House ON levels are kept. ACT had no One Nation Senate group, so ACT factors are 1.
Inputs: data/raw/AEC2025_SENATE_ON_BY_DIVISION.psv (AEC SenateFirstPrefsByDivisionByVoteType, formal votes) and
data/derived/AEC 2025 House first preferences (HouseFirstPrefsByCandidateByVoteTypeDownload-31496.csv path argument)."""
import sys
import pandas as pd
house_csv = sys.argv[1]
s = pd.read_csv('data/raw/AEC2025_SENATE_ON_BY_DIVISION.psv', sep='|', header=None, names=['div', 'sen_on', 'sen_formal'])
s[['State', 'Division']] = s['div'].str.split(':', expand=True)
h = pd.read_csv(house_csv, skiprows=1); h = h[h.Surname != 'Informal']
tot = h.groupby(['StateAb', 'DivisionNm']).TotalVotes.sum(); on = h[h.PartyAb == 'ON'].groupby(['StateAb', 'DivisionNm']).TotalVotes.sum()
hd = pd.DataFrame({'house_on': on, 'house_formal': tot}).fillna(0).reset_index().rename(columns={'StateAb': 'State', 'DivisionNm': 'Division'})
d = s.merge(hd, on=['State', 'Division'], how='outer', validate='one_to_one')
assert d.notna().all().all() and len(d) == 150, d[d.isna().any(axis=1)]
st = d.groupby('State')[['sen_on', 'sen_formal', 'house_on', 'house_formal']].transform('sum')
sr = (d.sen_on / d.sen_formal) / (st.sen_on / st.sen_formal)
hr = (d.house_on / d.house_formal) / (st.house_on / st.house_formal)
d['factor'] = (sr / hr).where((d.State != 'ACT') & (d.house_on > 0), 1.0)
d['house_on_pct'] = 100 * d.house_on / d.house_formal; d['senate_on_pct'] = 100 * d.sen_on / d.sen_formal
d[['Division', 'State', 'house_on_pct', 'senate_on_pct', 'factor']].round(4).sort_values('Division').to_csv('data/raw/ON_SENATE_ADJUSTMENT_2025.csv', index=False)
print(d.factor.describe().round(3).to_string()); print(d.sort_values('factor')[['Division', 'State', 'factor']].iloc[[0, 1, 2, -3, -2, -1]].round(2).to_string(index=False))
