"""Extract vote deltas from the rotated WAEC district result tables."""
from pathlib import Path
import re
import sys
import pandas as pd
import pdfplumber

ROOT=Path(__file__).resolve().parent
COLORS={"LIB","NATS","GRN"}


def words_at(words, x):
    return [w for w in words if abs(w["x0"]-x)<1.1]


def value(word):
    return int(word["text"].replace(",",""))


def numeric(words):
    return [w for w in words if re.fullmatch(r"-?\d[\d,]*",w["text"])]


records=[]
with pdfplumber.open(Path(sys.argv[1])) as report:
    for i in range(46,164,2):
        page=report.pages[i]
        title=page.filter(lambda box:box.get("upright") is not False).extract_text().splitlines()[0]
        if " Electoral District" not in title:
            continue
        district=title.split(" Electoral District")[0]
        words=page.filter(lambda box:box.get("upright") is False).extract_words(line_dir_rotated="ltr",char_dir_rotated="btt")
        header=next((w for w in words if w["text"]=="Polling" and 55<w["x0"]<100),None)
        if header is None:
            continue
        parties=[]
        for word in words_at(words,header["x0"])[2:]:
            if word["text"] in {"Total","Votes","Informal"}:
                break
            parties.append(word["text"])
        if "PHON" not in parties:
            continue
        first=next((w for w in words if w["text"]=="First" and any(
            n["text"]=="Preference" for n in words_at(words,w["x0"]))),None)
        if first is None:
            first_exclusion = next((w["x0"] for w in words if w["text"]=="Excluded" and w["x0"]>350),0)
            first = next((w for w in words if w["text"]=="Progressive" and 330<w["x0"]<first_exclusion),None)
        if first is None:
            print(district,"missing distribution")
            continue
        cells=numeric(words_at(words,first["x0"]))
        if len(cells)!=len(parties)+3 or sum(map(value,cells[:-3]))!=value(cells[-3]):
            print(district,"unmatched first-preference row",len(cells),parties)
            continue
        locations=[cell["top"] for cell in cells[:-3]]
        primary=dict(zip(parties,map(value,cells[:-3])))
        active=set(range(len(parties)))
        exclusions=[w for w in words if w["text"]=="Excluded" and w["x0"]>first["x0"]]
        for count,marker in enumerate(exclusions,1):
            row=numeric(words_at(words,marker["x0"]))
            votes={}
            for j,cell in enumerate(locations):
                num=[n for n in row if abs(n["top"]-cell)<2]
                if num:
                    assert len(num)==1
                    votes[j]=value(num[0])
            sources=[j for j,v in votes.items() if v<0]
            assert len(sources)==1,(district,count,votes)
            source=sources[0]
            active.remove(source)
            if parties[source] not in COLORS or not any(parties[j] == "PHON" for j in active):
                continue
            assert sum(votes.get(j,0) for j in active)<=-votes[source]
            for j in sorted(active):
                records.append(dict(district=district,pdf_page=i+1,count=count,
                                    excluded=parties[source],excluded_tally=-votes[source],
                                    field="+".join(sorted(parties[j] for j in active)),recipient=parties[j],
                                    transfer_votes=votes.get(j,0),share=votes.get(j,0)/-votes[source]))
        page.close()
pd.DataFrame(records).to_csv(ROOT/"data/waec_2025_flows.csv",index=False)
