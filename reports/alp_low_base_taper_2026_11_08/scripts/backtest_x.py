import pandas as pd, numpy as np, sys
D=sys.argv[1]
ids={2007:13745,2010:15508,2013:17496,2016:20499,2019:24310,2022:27966,2025:31496}
def load(y):
    d=pd.read_csv(f'{D}/c_{ids[y]}.csv',skiprows=1)
    d['div']=d.DivisionNm.str.upper().str.strip()
    tot=d.groupby('div').TotalVotes.sum()
    alp=d[d.PartyAb.isin(['ALP','CLR'])].groupby('div').TotalVotes.sum().reindex(tot.index).fillna(0)
    return alp/tot
res=[]; rows=[]
for y1,y2 in [(2007,2010),(2010,2013),(2013,2016),(2016,2019),(2019,2022),(2022,2025)]:
    a,b=load(y1),load(y2); common=a.index.intersection(b.index)
    a,b=a[common],b[common]; keep=(a>0)&(b>0)&~a.index.isin(['NEW ENGLAND','LYNE']); a,b=a[keep],b[keep]
    swing=b.mean()-a.mean()
    preds={'additive':(a+swing).clip(lower=0),'proportional':a*b.mean()/a.mean()}
    for K in (0.20,0.25,0.30):
        t=a+swing*np.minimum(1,a/K)
        hi=a>=K; t[hi]+= (b.mean()-t.mean())*len(t)/hi.sum()   # restore equal-seat mean
        preds[f'taper{int(K*100)}']=t
    for lo_name,mask in [('all',a>=0),('B<30',a<0.30),('B<20',a<0.20)]:
        r={'pair':f'{y1}-{y2}','swing_pp':round(swing*100,2),'subset':lo_name,'n':int(mask.sum())}
        for k,p in preds.items():
            e=(p-b)[mask]*100; r[k+'_MAE']=round(e.abs().mean(),2); r[k+'_bias']=round(e.mean(),2)
        res.append(r)
    for d_ in common[keep]:
        if a[d_]<0.20: rows.append((f'{y1}-{y2}',d_,round(a[d_]*100,1),round(b[d_]*100,1),round(preds['additive'][d_]*100,1),round(preds['taper30'][d_]*100,1),round(preds['proportional'][d_]*100,1)))
R=pd.DataFrame(res); pd.set_option('display.width',250)
cols=['pair','swing_pp','subset','n']+[c for c in R.columns if c.endswith('_MAE')]
print(R[cols].to_string(index=False)); print()
print(R[['pair','subset']+[c for c in R.columns if c.endswith('_bias')]].to_string(index=False))
L=pd.DataFrame(rows,columns=['pair','div','prev','actual','additive','taper30','prop'])
print(); print(L[L.pair.isin(['2007-2010','2010-2013'])].sort_values('prev').to_string(index=False))
