"""Extract the published Q4 HTML seat table (the same JSON feeds printed percentages)."""
import argparse
import csv
import json
import re
from pathlib import Path

def extract(html, destination, expected):
    page=Path(html).read_text()
    data=json.loads(re.search(r'<script type="application/json" id="poll-data">(.*?)</script>',page,re.S).group(1))
    assert data['survey']['respondents']==7874
    assert '13 October to 2 December 2026' in page
    fields=['vendor','release_date','fieldwork_start','fieldwork_end','sample_size','boundaries','categories','division','ALP','LNP','GRN','ON','IND','OTH']
    rows=[]
    for seat in data['seats']:
        name="O'Donoghue" if seat['name']=='Grey' else seat['name']
        pv=seat['pv']
        assert set(pv)=={'ALP','LNP','GRN','ONP','OTH'} and sum(pv.values())==100
        rows.append(['DemosAU','2026-12-18','2026-10-13','2026-12-02',7874,'FED_2025','pooled',name,pv['ALP'],pv['LNP'],pv['GRN'],pv['ONP'],'',pv['OTH']])
    assert len(rows)==len(expected)==150 and {r[7] for r in rows}==expected
    with Path(destination).open('w',newline='') as f:
        writer=csv.writer(f,lineterminator='\n');writer.writerow(fields);writer.writerows(sorted(rows,key=lambda r:r[7]))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('html');p.add_argument('output');p.add_argument('redbridge');a=p.parse_args()
    with open(a.redbridge) as stream: names={r['division'] for r in csv.DictReader(stream)}
    extract(a.html,a.output,names)
