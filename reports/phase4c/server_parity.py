"""Exercise the private calculator queue and HTTP handler with a frozen federal fixture."""
import argparse
import hashlib
from io import BytesIO
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
from zipfile import ZipFile, ZIP_DEFLATED
from http.cookiejar import CookieJar
from urllib.parse import urljoin, urlsplit
from urllib.request import HTTPCookieProcessor, Request, build_opener
from uuid import uuid4

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[1]
WEBSITE = ROOT.parents[1]/"State Model/election-website"
parity_source = ROOT.parent/"analysis/release_sync_2026_12/parity.py"
spec = importlib.util.spec_from_file_location("release_parity",parity_source)
gate = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gate)
current = json.loads((OUT.parent/"phase4/current_polling.json").read_text())
gate.SCENARIOS["current"] = current["targets"]


class MemoryConnection:
    """Loopback HTTP framing without binding a network port."""
    def __init__(self, request):
        self.request = BytesIO(request)
        self.response = BytesIO()

    def makefile(self, mode, *args):
        return self.request if "r" in mode else self.response

    def sendall(self, payload):
        self.response.write(payload)


def request(handler, method, path, payload=None):
    body = json.dumps(payload).encode() if payload is not None else b""
    wire = MemoryConnection(
        f"{method} {path} HTTP/1.0\r\nContent-Length: {len(body)}\r\n\r\n".encode()+body)
    handler(wire,("127.0.0.1",0),object())
    header,body=wire.response.getvalue().split(b"\r\n\r\n",1)
    return int(header.split(b" ",2)[1]),json.loads(body)


def materialize(base, commit, scenario):
    staging=base/"staging"
    staging.mkdir()
    gate.freeze_web(staging,WEBSITE,ROOT,commit)
    if scenario=="current":
        params=staging/"data/raw/FORECAST PARAMS.csv"
        params.write_text(params.read_text().replace("POLL_HORIZON_MONTHS,0,",
                                                     f'POLL_HORIZON_MONTHS,{current["horizon_months"]},'))
    bundle=base/"data/browser-calculator"
    bundle.mkdir(parents=True)
    files={}
    archive=bundle/"model.zip"
    with ZipFile(archive,"w",compression=ZIP_DEFLATED) as zip_file:
        for f in sorted(staging.rglob("*")):
            if f.is_file():
                key=f.relative_to(staging).as_posix()
                files[key]=hashlib.sha256(f.read_bytes()).hexdigest()
                zip_file.write(f,key)
    manifest=dict(release_id="phase4c-federal-fixture",model_commit=commit,model_version="phase4c-fixture",
                  model_zip_sha256=hashlib.sha256(archive.read_bytes()).hexdigest(),files=files)
    (bundle/"manifest.json").write_text(json.dumps(manifest))
    (base/"selected-release.json").write_text(json.dumps({"release_id":manifest["release_id"]}))
    (base/"backend").symlink_to(WEBSITE/"backend",target_is_directory=True)
    return manifest


def expected(staging,payload):
    code="import bridge,json,sys; print(json.dumps(bridge.calculate(json.load(sys.stdin)),allow_nan=False))"
    return json.loads(subprocess.check_output([sys.executable,"-B","-c",code],cwd=staging,
                                              input=json.dumps(payload),text=True))


def max_numeric_delta(actual, expected, path="result"):
    if isinstance(actual,dict) and isinstance(expected,dict):
        assert actual.keys()==expected.keys(), path
        return max((max_numeric_delta(actual[k],expected[k],f"{path}.{k}") for k in actual),default=0)
    if isinstance(actual,list) and isinstance(expected,list):
        assert len(actual)==len(expected),path
        return max((max_numeric_delta(a,b,f"{path}[{i}]") for i,(a,b) in
                    enumerate(zip(actual,expected,strict=True))),default=0)
    if type(actual) in (int,float) and type(expected) in (int,float):
        delta=abs(actual-expected)
        assert delta<=1e-10, (path,actual,expected)
        return delta
    assert actual==expected,(path,actual,expected)
    return 0


def fixture():
    sys.dont_write_bytecode = True
    os.environ["PYTHONHASHSEED"] = "0"  # Match the production Dockerfile for subprocesses.
    sys.path.insert(0,str(WEBSITE/"backend"))
    import local_server
    from container_server import make_handler

    validation=local_server.validate
    commit=gate.rev(ROOT,"HEAD")
    results=[]
    for scenario,targets in gate.SCENARIOS.items():
        with TemporaryDirectory() as scratch:
            root=Path(scratch)
            manifest=materialize(root,commit,scenario)
            local_server.ROOT=root
            model,metadata=local_server.extract_bundle(root/"verified")
            jobs=local_server.Jobs(root/"jobs",model,capacity=1,timeout=240)
            handler=make_handler(jobs,metadata)
            try:
                health_code,health=request(handler,"GET","/health")
                assert health_code==200 and health["model_commit"]==commit
                assert health["model_zip_sha256"]==manifest["model_zip_sha256"]
                payload=dict(targets=targets,draws=50)
                local_server.validate=validation
                original_status,_=request(handler,"POST","/jobs",payload)
                assert original_status==400  # The checked-in Victoria whitelist is 0 or 500.
                def validate_federal(value):
                    if type(value["draws"]) is not int or value["draws"] not in (0,50):
                        raise ValueError("Unsupported federal fixture draw count.")
                    validation({**value,"draws":0})
                    return value
                local_server.validate=validate_federal
                for draw_count in (0,50):
                    payload=dict(targets=targets,draws=draw_count)
                    started=time.monotonic()
                    status,queued=request(handler,"POST","/jobs",payload)
                    assert status==202
                    while time.monotonic()-started<240:
                        _,job=request(handler,"GET","/jobs/"+queued["token"])
                        if job["state"] in local_server.TERMINAL:
                            break
                        time.sleep(.15)
                    elapsed=time.monotonic()-started
                    assert job["state"]=="completed",job
                    delta=max_numeric_delta(job["result"],expected(root/"staging",payload))
                    results.append(dict(commit=commit,scenario=scenario,draws=draw_count,
                                        elapsed_seconds=elapsed,payload_matches=True,max_numeric_delta=delta,
                                        stock_50_status=original_status,
                                        model_zip_sha256=manifest["model_zip_sha256"]))
            finally:
                local_server.validate=validation
                jobs.close()
    import pandas as pd
    pd.DataFrame(results).to_csv(OUT/"server_fixture_parity.csv",index=False)


def live_gate(base_url, receipt_path):
    """Opt-in POST/poll parity against a separately staged federal endpoint."""
    receipt=json.loads(receipt_path.read_text())
    commit=gate.rev(ROOT,"HEAD")
    fields=("model_commit","model_zip_sha256","model_version")
    assert receipt["model_commit"]==commit
    for field in fields:
        assert receipt[field],field
    origin=base_url.rstrip("/")
    parsed=urlsplit(origin)
    if parsed.scheme!="https" or not parsed.netloc or parsed.path or parsed.query or parsed.fragment or parsed.username or parsed.password:
        raise ValueError("Supply the HTTPS site origin without a path or credentials.")
    client=build_opener(HTTPCookieProcessor(CookieJar()))
    # These inputs exercise the release's ordinary configured horizon.
    for scenario in ("default","on28"):
        with TemporaryDirectory() as scratch:
            staging=Path(scratch)
            gate.freeze_web(staging,WEBSITE,ROOT,commit)
            for draws in (0,50):
                payload=dict(targets=gate.SCENARIOS[scenario],draws=draws)
                post=Request(origin+"/api/scenarios",data=json.dumps(payload).encode(),
                             headers={"Content-Type":"application/json","Origin":origin,
                                      "Idempotency-Key":str(uuid4())})
                with client.open(post,timeout=20) as response:
                    job=json.load(response)
                if not job.get("cached"):
                    path=job["url"]
                    if not path.startswith("/api/scenarios/") or urlsplit(path).netloc:
                        raise ValueError("Unexpected public job URL.")
                    deadline=time.monotonic()+180
                    while time.monotonic()<deadline:
                        with client.open(urljoin(origin,path),timeout=20) as response:
                            job=json.load(response)
                        if job["state"] in {"completed","failed","cancelled"}:
                            break
                        time.sleep(2)
                    assert job["state"]=="completed",job
                result=job["result"]
                for field in fields:
                    assert result.pop(field,None)==receipt[field],f"Federal result identity mismatch: {field}"
                delta=max_numeric_delta(result,expected(staging,payload))
                print(json.dumps({"scenario":scenario,"draws":draws,"commit":commit,"max_numeric_delta":delta}))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live-base-url",help="Explicitly exercise a staged HTTPS federal calculator")
    parser.add_argument("--release-receipt",type=Path,help="Staged federal model identity receipt")
    args=parser.parse_args()
    if bool(args.live_base_url)!=bool(args.release_receipt):
        parser.error("The live origin and release receipt must be provided together.")
    if args.live_base_url:
        live_gate(args.live_base_url,args.release_receipt)
    else:
        fixture()
