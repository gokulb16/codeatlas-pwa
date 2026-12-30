"""Test real local HTTP endpoints with a mock Ollama. Does not use internet."""
import importlib.util, json, pathlib, threading, urllib.request, urllib.error
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
root=pathlib.Path(__file__).resolve().parent.parent
spec=importlib.util.spec_from_file_location("codeatlas_start",root/"start.py")
mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
class Mock(BaseHTTPRequestHandler):
    def do_GET(self):
        out=b'{"models":[{"name":"local-test:1b"}]}'
        self.send_response(200);self.send_header("Content-Type","application/json");self.send_header("Content-Length",str(len(out)));self.end_headers();self.wfile.write(out)
    def do_POST(self):
        data=json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        assert data["model"]=="local-test:1b"
        assert data["stream"] is True
        out=b'{"message":{"content":"Local answer"},"done":true}\n'
        self.send_response(200);self.send_header("Content-Type","application/x-ndjson");self.send_header("Content-Length",str(len(out)));self.end_headers();self.wfile.write(out)
def test():
    mock=ThreadingHTTPServer(("127.0.0.1",11434),Mock)
    app=ThreadingHTTPServer(("127.0.0.1",8765),mod.Handler)
    for s in [mock,app]:threading.Thread(target=s.serve_forever,daemon=True).start()
    try:
        for p in ["/","/index.html","/style.css","/catalog.js","/app.js","/practice.js","/local-ai.js","/manifest.webmanifest","/sw.js","/icon-192.png","/icon-512.png","/icon-180.png"]:
            with urllib.request.urlopen(mod.ORIGIN+p,timeout=5) as r:assert r.status==200 and len(r.read())>0
        with urllib.request.urlopen(mod.ORIGIN+"/api/ollama/tags",timeout=5) as r:assert json.load(r)["models"][0]["name"]=="local-test:1b"
        payload=json.dumps({"model":"local-test:1b","messages":[{"role":"user","content":"Test"}]}).encode()
        req=urllib.request.Request(mod.ORIGIN+"/api/ollama/chat",data=payload,headers={"Content-Type":"application/json","Origin":mod.ORIGIN})
        with urllib.request.urlopen(req,timeout=5) as r: assert json.loads(r.read())["message"]["content"]=="Local answer"
        bad=urllib.request.Request(mod.ORIGIN+"/api/ollama/chat",data=payload,headers={"Content-Type":"application/json","Origin":"https://example.org"})
        try:urllib.request.urlopen(bad,timeout=5);raise AssertionError("Cross-origin accepted")
        except urllib.error.HTTPError as e:assert e.code==403
        print("PASS: local HTTP assets, loopback-only launcher, model detection and streaming mock chat, cross-origin rejection")
    finally:
        for s in [mock,app]:s.shutdown();s.server_close()
if __name__=="__main__":test()
