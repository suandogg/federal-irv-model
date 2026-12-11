"""Test compiled central counts in a local Chrome worker. Never publish failed candidates."""
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json, sys, threading, hashlib
from pathlib import Path
from playwright.sync_api import sync_playwright

root,runtime = [Path(p).resolve() for p in sys.argv[1:]]
class Handler(SimpleHTTPRequestHandler):
    def translate_path(self,path):
        if path.startswith('/nsw/pyodide/'):
            return str(runtime/Path(path).name)
        return str(root/Path(path).name)
    def log_message(self,*args):
        pass

(root/'test.html').write_text('<!DOCTYPE html><title>Parity</title>')
(root/'gate.mjs').write_text("""
import {loadPyodide} from '/nsw/pyodide/pyodide.mjs';
try {
 const py=await loadPyodide({indexURL:location.origin+'/nsw/pyodide/'});
 await py.loadPackage('numpy');
 py.FS.mkdirTree('/model');
 py.unpackArchive(new Uint8Array(await (await fetch('/model.zip')).arrayBuffer()),'zip',{extractDir:'/model'});
 py.globals.set('cases',await (await fetch('/cases.json')).text());
 py.runPython("import sys,os,json\\nos.chdir('/model')\\nsys.path.insert(0,'/model')\\nfrom SRC.federal_web import calculate");
 const results=[];
 for (const c of JSON.parse(py.globals.get('cases'))) {
   const start=performance.now();
   py.globals.set('payload',JSON.stringify(c));
   const r=py.runPython('json.dumps(calculate(json.loads(payload)),allow_nan=False)');
   results.push([r,performance.now()-start]);
 }
 postMessage(results);
} catch(e){postMessage(String(e))}
""")
server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
threading.Thread(target=server.serve_forever,daemon=True).start()
origin='http://127.0.0.1:'+str(server.server_port)
with sync_playwright() as pw:
    browser=pw.chromium.launch(channel='chrome',headless=True)
    context=browser.new_context()
    urls=[]
    context.on('request',lambda r:urls.append(r.url))
    page=context.new_page()
    page.goto(origin+'/test.html')
    output=page.evaluate("""()=>new Promise((resolve,reject)=>{
    const w=new Worker('/gate.mjs',{type:'module'});
    w.onmessage=e=>resolve(e.data);w.onerror=e=>reject(Error(e.message))})""")
    print(urls)
    assert all(u.startswith(origin+'/') for u in urls)
    if isinstance(output,str):raise RuntimeError(output)
    actual=[json.loads(x[0]) for x in output]
    expected=json.loads((root/'native.json').read_text())
    print('times (ms)',[round(x[1]) for x in output])
    print('exact scenarios',sum(x==y for x,y in zip(actual,expected,strict=True)))
    (root/'chrome.json').write_text(json.dumps(actual))
    from federal_parity import compare
    if len(actual)!=21 or any(len(c['central'])!=150 for c in actual):
        raise ValueError('Incomplete scenario set')
    worst = compare(actual, expected)
    print('Maximum error (pp)', worst)
    (root/'parity.json').write_text(json.dumps(dict(
        model_zip_sha256=hashlib.sha256((root/'model.zip').read_bytes()).hexdigest(),
        max_error_pp=worst, cases=len(actual), python=[3,13], max_browser_draws=0,
        targets=expected[0]['targets'])))
    print('Passed',hashlib.sha256((root/'model.zip').read_bytes()).hexdigest())
