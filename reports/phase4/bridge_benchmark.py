"""Time the real website bridge against a frozen federal model in native Python."""
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from time import perf_counter

from history import OUT,ROOT
sys.path.insert(0,str(OUT.parent/"f9"))
from parity import parity


def main():
    current = json.loads((OUT/"current_polling.json").read_text())
    with TemporaryDirectory() as temporary:
        model = Path(temporary)
        commit = parity.rev(ROOT,"HEAD")
        parity.freeze_web(model,parity.WEBSITE,ROOT,commit)
        settings = model/"data/raw/FORECAST PARAMS.csv"
        settings.write_text(settings.read_text().replace("POLL_HORIZON_MONTHS,0,","POLL_HORIZON_MONTHS,16,"))
        sys.path.insert(0,str(model))
        os.chdir(model)
        import bridge

        measurements = []
        for draws in (0,20,200):
            started = perf_counter()
            result = bridge.calculate(dict(targets=current["targets"],draws=draws))
            measurements.append(dict(draws=draws,seconds=perf_counter()-started,
                                     json_bytes=len(json.dumps(result,separators=(",",":")).encode())))
        (OUT/"native_bridge_timings.json").write_text(
            json.dumps(dict(commit=commit,current_polling=True,runs=measurements),indent=2)+"\n")


if __name__=="__main__":
    main()
