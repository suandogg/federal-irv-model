"""Run the release parity gate against isolated snapshots and time the website bridge."""
import argparse
from contextlib import redirect_stdout
import importlib.util
from io import StringIO
import json
import os
from pathlib import Path
import subprocess
import sys
from time import perf_counter

import pandas as pd


OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[1]
BASE = ROOT.parent/"analysis/release_sync_2026_12/parity.py"
spec = importlib.util.spec_from_file_location("release_parity", BASE)
parity = importlib.util.module_from_spec(spec)
spec.loader.exec_module(parity)


def worker(side, mode, scenario, draws, origin):
    from SRC import forecast_params

    original = forecast_params.load_forecast_params

    def settings(*args, **kwargs):
        values, source = original(*args, **kwargs)
        return {**values,"ORIGIN_TRACKING":int(origin)}, source

    forecast_params.load_forecast_params = settings
    metrics = {}
    if side == "website":
        import bridge
        calculate = bridge.calculate

        def measured(payload):
            started = perf_counter()
            result = calculate(payload)
            metrics["bridge_seconds"] = perf_counter()-started
            metrics["bridge_json_bytes"] = len(json.dumps(result, separators=(",",":")).encode())
            return result

        bridge.calculate = measured
    output = StringIO()
    with redirect_stdout(output):
        parity.worker(side, mode, scenario, int(draws))
    result = json.loads(output.getvalue())
    result["metrics"] = metrics
    print(json.dumps(result))


def run(args):
    measurements = []

    def adapted(root, side, mode, scenario, draws):
        env = dict(os.environ, PYTHONPATH=os.pathsep.join([str(root),os.environ.get("PYTHONPATH","")]))
        result = subprocess.check_output([
            sys.executable,str(__file__),"--worker",side,mode,scenario,str(draws),str(args.origin)
        ], cwd=root, env=env, text=True)
        payload = json.loads(result)
        if side == "website":
            measurements.append(dict(mode=mode,scenario=scenario,draws=draws,origin_tracking=args.origin,
                                     **payload.pop("metrics")))
        return payload

    parity.OUT = OUT
    parity.run_worker = adapted
    code = parity.compare(args)
    pd.DataFrame(measurements).sort_values(["mode","scenario"]).to_csv(
        OUT/f"{args.label}_bridge_metrics.csv",index=False)
    return code


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--worker":
        worker(*sys.argv[2:])
    else:
        parser = argparse.ArgumentParser()
        parser.add_argument("--repo",type=Path,default=ROOT)
        parser.add_argument("--website",type=Path,default=parity.WEBSITE)
        parser.add_argument("--streamlit-commit",default="HEAD")
        parser.add_argument("--website-commit",default="HEAD")
        parser.add_argument("--origin",type=int,choices=(0,1),required=True)
        parser.add_argument("--label",required=True)
        parser.add_argument("--draws",type=int,default=20)
        sys.exit(run(parser.parse_args()))
