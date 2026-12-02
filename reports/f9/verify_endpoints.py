"""Check both destinations for each transcribed AEC Tally Room candidate row."""
from pathlib import Path
import pandas as pd

OUT = Path(__file__).resolve().parent
FILE = OUT.parent/"phase3_review/aec_endpoint_evidence.csv"
PUBLIC_COUNTS = {
    "Hunter": ("ON","ALP", [(16829,3461),(2743,2912),(654,975),(1825,819),
                           (1574,933),(3065,1003),(1045,7241)]),
    "Bean": ("IND","ALP", [(18942,4723),(4938,4819)]),
    "Canberra": ("GRN","ALP", [(440,782),(4227,5960),(4578,12523),(720,538)]),
    "Banks": ("ALP","LNP", [(1662,1768),(1093,2573),(467,221),(734,1944),
                            (10495,1261),(1340,655)]),
}
evidence = pd.read_csv(FILE)
evidence["verification_status"] = "not sampled"
for seat,(first,second,values) in PUBLIC_COUNTS.items():
    selected = evidence[evidence.year.eq(2025) & evidence.seat.eq(seat)]
    counts = selected.pivot(index="candidate",columns="recipient",values="votes")
    assert sorted(map(tuple,counts[[first,second]].to_numpy())) == sorted(values), seat
    evidence.loc[selected.index,"verification_status"] = "verified"
evidence.to_csv(FILE,index=False)
evidence[evidence.verification_status.eq("verified")].to_csv(OUT/"verified_endpoints.csv",index=False)
