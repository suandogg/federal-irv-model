"""Restartable, parity-gated 19 Dec release/backcast queue; local only."""
import argparse, hashlib, json, os, shutil, subprocess, sys
from pathlib import Path
import numpy as np
from federal_runs import ROOT, RELEASE_DATE, BACKCAST_DATES, SEED_BASE

def run(report):
    report=report.resolve()
    snapshot=report/'poll-snapshot.json'
    expected_commit=subprocess.check_output(['git','-C',str(ROOT),'rev-parse','HEAD'],text=True).strip()
    expected_snapshot=hashlib.sha256(snapshot.read_bytes()).hexdigest()
    if subprocess.check_output(['git','-C',str(ROOT),'status','--porcelain'],text=True).strip():
        raise RuntimeError('Queue requires clean committed federal inputs')
    lock=report/'queue-inputs.json'
    manifest={'engine_commit':expected_commit,'snapshot_sha256':expected_snapshot,'release_date':RELEASE_DATE.isoformat(),'draws':82000}
    if lock.exists() and json.loads(lock.read_text())!=manifest:raise RuntimeError('Queue inputs changed; use a new directory')
    lock.write_text(json.dumps(manifest,indent=2)+'\n')
    out=report/'out'
    def receipt(dir,d,k,capture):
        f=dir/d.isoformat()/f'chunk{k}.json'
        if not f.exists():return None
        x=json.loads(f.read_text())
        assert x['engine_commit']==expected_commit and x['snapshot_sha256']==expected_snapshot and x['capture']==capture and x['chunk_draws']==1000 and x['seed']==SEED_BASE+k
        assert (dir/d.isoformat()/f'chunk{k}.npz').exists()
        return x
    def chunk(dir,d,k,capture=True):
        x=receipt(dir,d,k,capture)
        if x is not None:return x
        if subprocess.check_output(['git','-C',str(ROOT),'rev-parse','HEAD'],text=True).strip()!=expected_commit or subprocess.check_output(['git','-C',str(ROOT),'status','--porcelain'],text=True).strip():
            raise RuntimeError('Engine changed during queue')
        args=[sys.executable,str(ROOT/'tools/federal_runs.py'),'chunk',str(snapshot),str(dir),d.isoformat(),str(k),'1000']
        if not capture:args.append('--without-stages')
        subprocess.run(args,cwd=ROOT,check=True,env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1',OPENBLAS_NUM_THREADS='1'))
        return receipt(dir,d,k,capture)
    no=report/'parity-baseline';yes=report/'parity-recorded'
    a=chunk(no,RELEASE_DATE,0,False);b=chunk(yes,RELEASE_DATE,0,True)
    d=RELEASE_DATE.isoformat()
    with np.load(no/d/'chunk0.npz',allow_pickle=True) as x,np.load(yes/d/'chunk0.npz',allow_pickle=True) as y:
        for field in ('winners','runners_up','counts','primaries','divisions','parties'):
            np.testing.assert_array_equal(x[field],y[field],err_msg=field)
    gate={'passed':True,'draws':1000,'engine_commit':expected_commit,'baseline_seconds':a['elapsed_seconds'],'recorded_seconds':b['elapsed_seconds'],'extra_runtime_pct':100*(b['elapsed_seconds']/a['elapsed_seconds']-1)}
    (report/'parity-gate.json').write_text(json.dumps(gate,indent=2)+'\n')
    print('GATE PASSED',gate,flush=True)
    (out/d).mkdir(parents=True,exist_ok=True)
    for name in ('chunk0.npz','chunk0.json','meta.json'):
        if not (out/d/name).exists():shutil.copyfile(yes/d/name,out/d/name)
    for day,n in [(RELEASE_DATE,10),*((x,4) for x in BACKCAST_DATES)]:
        for k in range(n):chunk(out,day,k)
        print('DATE COMPLETE',day,n*1000,flush=True)
    subprocess.run([sys.executable,str(ROOT/'tools/federal_runs_aggregate.py'),str(out),d],cwd=ROOT,check=True)
    print('ALL 82 CHUNKS AND AGGREGATION COMPLETE; preview requires separate parity checks',flush=True)
if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('report',type=Path);a=parser.parse_args();run(a.report)
