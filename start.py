#!/usr/bin/env python3
"""Serve CodeAtlas on loopback. No third-party packages or internet needed."""
import argparse, http.client, json, os, sys, threading, webbrowser
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit
APP = Path(__file__).resolve().parent / "app"
HOST, PORT = "127.0.0.1", 8765
ORIGIN = f"http://{HOST}:{PORT}"
class Handler(SimpleHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    def __init__(self,*args,**kwargs):
        super().__init__(*args,directory=str(APP),**kwargs)
    def end_headers(self):
        self.send_header("X-Content-Type-Options","nosniff")
        self.send_header("Referrer-Policy","no-referrer")
        self.send_header("Content-Security-Policy","default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self' http://127.0.0.1:11434; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'")
        super().end_headers()
    def guess_type(self,path):
        if path.endswith(".webmanifest"):return "application/manifest+json"
        return super().guess_type(path)
    def safe_host(self):
        if self.headers.get("Host") != f"{HOST}:{PORT}":
            self.send_error(403);return False
        return True
    def do_GET(self):
        if not self.safe_host():return
        p=urlsplit(self.path).path
        if p=="/api/ollama/tags":self.proxy("/api/tags",None);return
        if p.startswith("/api/"):self.send_error(404);return
        if p=="/" or p in {"/"+f.name for f in APP.iterdir() if f.is_file()}:super().do_GET()
        else:self.send_error(404)
    def do_POST(self):
        if not self.safe_host():return
        if self.path!="/api/ollama/chat":self.send_error(404);return
        if self.headers.get("Origin")!=ORIGIN or self.headers.get("Content-Type","").split(";")[0]!="application/json":
            self.send_error(403);return
        try:
            size=int(self.headers["Content-Length"])
            if not 0<size<=2_000_000:raise ValueError()
            data=json.loads(self.rfile.read(size))
            if not isinstance(data,dict) or not isinstance(data.get("model"),str) or not isinstance(data.get("messages"),list):raise ValueError()
            payload=json.dumps({"model":data["model"],"messages":data["messages"],"stream":True}).encode()
        except (KeyError,ValueError,TypeError):self.send_error(400);return
        self.proxy("/api/chat",payload)
    def proxy(self,path,payload):
        conn=http.client.HTTPConnection("127.0.0.1",11434,timeout=600)
        started=False
        try:
            conn.request("POST" if payload else "GET",path,body=payload,headers={"Content-Type":"application/json"} if payload else {})
            r=conn.getresponse()
            self.send_response(r.status);self.send_header("Content-Type",r.getheader("Content-Type","application/json"));self.send_header("Cache-Control","no-store");self.send_header("Connection","close");self.end_headers();started=True
            self.close_connection=True
            while True:
                chunk=r.read1(4096)
                if not chunk:break
                self.wfile.write(chunk);self.wfile.flush()
        except (BrokenPipeError,ConnectionResetError):pass
        except Exception:
            if not started:
                msg=b'{"error":"Ollama is not running on localhost:11434"}'
                self.send_response(503);self.send_header("Content-Type","application/json");self.send_header("Content-Length",str(len(msg)));self.end_headers();self.wfile.write(msg)
        finally:conn.close()
    def log_message(self, fmt,*args):
        print("[CodeAtlas]",fmt%args)
def main():
    parser=argparse.ArgumentParser();parser.add_argument("--open",action="store_true");args=parser.parse_args()
    try:server=ThreadingHTTPServer((HOST,PORT),Handler)
    except OSError:
        print("Port 8765 is already in use. If CodeAtlas is already running, open "+ORIGIN)
        if args.open:
            # Open only an existing trusted CodeAtlas local launcher.
            try:
                c=http.client.HTTPConnection(HOST,PORT,timeout=2);c.request("GET","/manifest.webmanifest");r=c.getresponse();d=json.loads(r.read());c.close()
                if d.get("name")=="CodeAtlas — Coding Workspace":webbrowser.open(ORIGIN)
            except Exception:pass
        return 1
    print("CodeAtlas is running at "+ORIGIN+"\nKeep this window open for the local Ollama proxy; press Ctrl+C to stop.")
    if args.open:threading.Timer(.6,lambda:webbrowser.open(ORIGIN)).start()
    try:server.serve_forever()
    except KeyboardInterrupt:pass
    finally:server.server_close()
    return 0
if __name__=="__main__":sys.exit(main())
