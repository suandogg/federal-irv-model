from SRC.seat_pair_shifts import shift, load_shifts, load_detours, enabled
from SRC.origin_tracking import distribution
import pandas as pd
from SRC.seat_pair_shifts import SHIFT_PATH

def test_wider_field_and_shocks_preserved():
    cats=('ALP','LNP','ON')
    rows=[('GRN','ALP','ON',.5)]
    base=[.5,.3,.2]
    assert shift(base,cats,'IND',rows)==base
    a=shift(base,cats,'GRN',rows)
    assert abs(sum(a)-1)<1e-12 and a[1]==base[1]
    assert a[0]>base[0]
    models={('SELF','GRN','ALP+LNP+ON'):({'ALP':.5,'LNP':.3,'ON':.2},'latent',20)}
    b=distribution(base,cats,'GRN','GRN','ALP+LNP+ON',models,True,{'GRN':{'ALP':1}},pair_shifts=rows)[0]
    c=distribution(base,cats,'GRN','GRN','ALP+LNP+ON',models,True,{'GRN':{'ALP':-1}},pair_shifts=rows)[0]
    assert b[0]>c[0]

def test_committed_calibration_and_replay_switch():
    t=pd.read_csv(SHIFT_PATH)
    assert t.division_key.nunique()==150
    assert ((t.after-t.target).abs()<=.0025).all()
    assert len(load_shifts())==150
    assert load_detours()['NAT'][1]==14481
    assert not enabled({'origin_pair_splits':[]})
    assert not enabled({'legacy_primary_builder':True})
    assert enabled({})

def test_audit_pairs_leave_reported_outputs_and_trace_unchanged():
    from SRC.loaders import load_seat_metadata, load_preference_matrices, load_params
    from SRC.candidate_irv import load_candidate_irv_evidence, run_candidate_irv_for_seat
    from SRC.origin_decomposition import ALL_PAIRS
    x=load_seat_metadata().iloc[0]
    m=load_preference_matrices()[x.division_key]
    p=load_params()
    e=load_candidate_irv_evidence()
    # Metadata is not a primary projection; use a complete synthetic seat.
    x=x.copy()
    for party,share in zip(('ALP','LNP','GRN','ON','IND','OTH'),(.25,.24,.14,.26,.05,.06)):
        x[party]=share
    a,t=run_candidate_irv_for_seat(x,m,p,e)
    b,u=run_candidate_irv_for_seat(x,m,dict(p,_audit_pairs=ALL_PAIRS),e)
    assert len(b.pop('_origin_pairs'))==6
    assert a==b and t==u

def test_anchor_order_and_weighted_national_targets():
    t=pd.read_csv(SHIFT_PATH)
    for key,group in t.groupby(['origin','a','b']):
        ordered=group.sort_values('anchor')
        assert (ordered.target.diff().dropna()>=-1e-9).all()
    from SRC.loaders import load_seat_metadata
    from SRC.irv import calibration_weights
    x=load_seat_metadata()
    weights=dict(zip(x.division_key,calibration_weights(x)))
    t['weight']=t.origin_mass*t.division_key.map(weights)
    for key,target in [(('GRN','ALP','ON'),.895),(('ON','LNP','ALP'),.7735),(('LNP','ALP','ON'),.352)]:
        g=t[(t.origin==key[0])&(t.a==key[1])&(t.b==key[2])]
        assert abs((g.after*g.weight).sum()/g.weight.sum()-target)<.0025
    # OTM-034a: freeze the pre-034 average over 107 non-inner-metro divisions, not the national mean.
    scope=set(x.loc[x.classification.isin({'Outer metro','Provincial','Rural'}),'division_key'])
    assert len(scope)==107
    for origin,target in [('ALP',.8382780895704689),('GRN',.8098032668137186)]:
        g=t[(t.origin==origin)&(t.a=='LNP')&(t.b=='ON')]
        subset=g[g.division_key.isin(scope)]
        assert abs((subset.target*subset.weight).sum()/subset.weight.sum()-target)<1e-9
        assert abs((subset.after*subset.weight).sum()/subset.weight.sum()-target)<.0025
        assert (g.target*g.weight).sum()/g.weight.sum()>target



def test_otm034_after_forecast_whole_pile_balance_not_observed_anchor():
    from SRC.origin_tracking import move_parcels
    def run(anchor=False, constraint=True, delta=0., alternative=.83):
        parcels={'ALP':{'ALP':.2,'GRN':.1}, 'LNP':{}, 'ON':{}}
        weights={'LNP':alternative,'ON':1-alternative}
        allocation,_=move_parcels(parcels,'ALP',('LNP','ON'),weights,{},anchor=anchor,
                                  constrain_total=constraint,pair_shifts=[('ALP','LNP','ON',delta)])
        return parcels,allocation
    _,before=run()
    p,after=run(delta=-.8)
    assert after['LNP']<before['LNP']
    assert abs(sum(after.values())-.3)<1e-10
    assert abs(p['LNP']['GRN']-0.083)<1e-9
    _,historical=run(anchor=True,delta=-.8)
    assert abs(historical['LNP']-before['LNP'])<1e-9
    _,shock=run(delta=-.8,alternative=.9)
    assert shock['LNP']>after['LNP']
