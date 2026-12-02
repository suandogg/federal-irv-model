"""Create a scratch-only Pyodide fixture around the unchanged website bridge."""
import hashlib
import json
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile

from history import OUT,ROOT
sys.path.insert(0,str(OUT.parent/"f9"))
from parity import parity


def main(destination):
    website = parity.WEBSITE
    destination.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory() as temporary:
        model = Path(temporary)
        commit = parity.rev(ROOT,"HEAD")
        parity.freeze_web(model,website,ROOT,commit)
        settings = model/"data/raw/FORECAST PARAMS.csv"
        source = settings.read_text().replace("POLL_HORIZON_MONTHS,0,","POLL_HORIZON_MONTHS,16,")
        settings.write_text(source)
        bundle = destination/"model.zip"
        with ZipFile(bundle,"w",compression=ZIP_DEFLATED) as archive:
            for entry in sorted(model.rglob("*")):
                if entry.is_file():
                    archive.write(entry,entry.relative_to(model))
    (destination/"provenance.json").write_text(json.dumps({"commit":commit,
        "model_zip_sha256":hashlib.sha256(bundle.read_bytes()).hexdigest()}))
    shutil.copyfile(website/"trials/browser-calculator/worker.mjs",destination/"worker.mjs")
    current = json.loads((OUT/"current_polling.json").read_text())["targets"]
    (destination/"index.html").write_text("""<!doctype html><meta charset="utf-8">
<title>Federal forecast timing fixture</title>
<label>Draws <input id="draws" value="20" type="number" min="0" max="200"></label>
<button id="run" disabled>Run federal model</button>
<pre id="status">Initialising worker</pre><pre id="results"></pre>
<script type="module">
const worker = new Worker('./worker.mjs',{type:'module'});
const status = document.getElementById('status'), run = document.getElementById('run');
const results = document.getElementById('results'), draws = document.getElementById('draws');
let started, count;
worker.onmessage = ({data}) => {
  if (data.type === 'ready') {
    run.disabled=false;
    results.textContent += JSON.stringify(data)+'\n';
  }
  if (data.type === 'status' || data.type === 'error') status.textContent=data.text;
  if (data.type === 'result') {
    const row={draws:count,seconds:(performance.now()-started)/1000,
      json_bytes:new TextEncoder().encode(JSON.stringify(data.result)).length};
    results.textContent += JSON.stringify(row)+'\n';
    run.disabled=false; status.textContent='Complete';
  }
};
run.onclick = () => {
  run.disabled=true; count=Number(draws.value); started=performance.now();
  worker.postMessage({draws:count,targets:TARGETS});
};
</script>""".replace("TARGETS",json.dumps(current)).replace("+'\n'","+'\\n'"))


if __name__=="__main__":
    main(Path(sys.argv[1]))
