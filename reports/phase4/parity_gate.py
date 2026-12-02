"""Check both calculator paths on the same frozen runtime, including live polling targets."""
import argparse
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys

from history import OUT,ROOT

source = ROOT.parent/"analysis/release_sync_2026_12/parity.py"
spec = importlib.util.spec_from_file_location("release_parity",source)
gate = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gate)
current = json.loads((OUT/"current_polling.json").read_text())
gate.SCENARIOS["current"] = current["targets"]


def worker(side,mode,scenario,draws):
    from SRC import forecast_params

    original = forecast_params.load_forecast_params

    def settings(*args,**kwargs):
        values,source = original(*args,**kwargs)
        if scenario == "current":
            values["POLL_HORIZON_MONTHS"] = current["horizon_months"]
        return values,source

    forecast_params.load_forecast_params = settings
    gate.worker(side,mode,scenario,int(draws))


def run_worker(root,side,mode,scenario,draws):
    env = dict(os.environ,PYTHONPATH=os.pathsep.join([str(root),os.environ.get("PYTHONPATH","")]))
    output = subprocess.check_output(
        [sys.executable,str(__file__),"--worker",side,mode,scenario,str(draws)],cwd=root,env=env,text=True)
    return json.loads(output)


if __name__ == "__main__":
    if sys.argv[1:2] == ["--worker"]:
        worker(*sys.argv[2:])
    else:
        parser = argparse.ArgumentParser()
        parser.add_argument("--repo",default=ROOT,type=Path)
        parser.add_argument("--website",default=gate.WEBSITE,type=Path)
        parser.add_argument("--streamlit-commit",default="HEAD")
        parser.add_argument("--website-commit",default="HEAD")
        parser.add_argument("--label",default="phase4_matched")
        parser.add_argument("--draws",default=20,type=int)
        gate.run_worker = run_worker
        sys.exit(gate.compare(parser.parse_args()))
