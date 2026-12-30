"""Collect public metadata only. Keep the last good row set on source failures."""
import datetime as dt
import json
import os
import pathlib
import re
import urllib.error
import urllib.parse
import urllib.request
import urllib.robotparser
from html.parser import HTMLParser
from concurrent.futures import ThreadPoolExecutor

ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT = ROOT / "app/catalog-snapshot.json"
UA = "CodeAtlasCatalog/1.0 (public metadata index; contact repository maintainer)"
SOURCE_NAMES = {"lc":"LeetCode","cc":"CodeChef","hr":"HackerRank","cf":"Codeforces","gfg":"GeeksforGeeks","gh":"GitHub","li":"LinkedIn","cs":"CSES"}
TAG_MAP = {"dp":"Dynamic Programming","binary search":"Binary Search","data structures":"Data Structures","math":"Math","greedy":"Greedy","graphs":"Graphs","trees":"Trees","strings":"Strings","sortings":"Sorting","dfs and similar":"DFS","two pointers":"Two Pointers","bitmasks":"Bit Manipulation","number theory":"Number Theory","hashing":"Hashing","brute force":"Brute Force","combinatorics":"Math","shortest paths":"Shortest Path","dsu":"Union Find"}
CSES_TAGS = {"sorting and searching":["Sorting","Arrays"],"dynamic programming":["Dynamic Programming"],"graph algorithms":["Graphs"],"range queries":["Segment Trees","Arrays"],"tree algorithms":["Trees"],"mathematics":["Math"],"string algorithms":["Strings"],"geometry":["Math"],"introductory problems":["Math"],"advanced techniques":["Data Structures"],"bitwise operations":["Bit Manipulation"],"construction problems":["Greedy"]}
def now():
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds").replace("+00:00","Z")
def request(url, headers=None):
    req = urllib.request.Request(url, headers={"User-Agent":UA,"Accept":"application/json, text/html;q=0.9, text/plain;q=0.8",**(headers or {})})
    with urllib.request.urlopen(req,timeout=22) as response:
        data=response.read(32*1024*1024+1)
        if len(data)>32*1024*1024: raise ValueError("public response too large")
        return data.decode("utf-8")
def row(source, key, title, url, tags, difficulty="Unrated", kind="problem"):
    if not title or not url.startswith("https://"): raise ValueError("invalid row")
    return {"id":source+":"+str(key),"source":source,"title":str(title)[:180],"url":url,"tags":list(dict.fromkeys(str(t)[:70] for t in tags if isinstance(t,str)))[:24],"difficulty":difficulty,"kind":kind,"origin":"Hourly public index"}
def codeforces(data=None):
    data=data if data is not None else json.loads(request("https://codeforces.com/api/problemset.problems"))
    if data.get("status")!="OK": raise ValueError("Codeforces API did not return OK")
    rows=[]
    for p in data["result"]["problems"]:
        cid,index,name=p.get("contestId"),str(p.get("index","")),p.get("name")
        if not isinstance(cid,int) or not re.fullmatch(r"[A-Za-z0-9]+",index) or not name: continue
        rating=p.get("rating")
        level="Unrated" if not isinstance(rating,int) else "Easy" if rating<=1200 else "Medium" if rating<=1900 else "Hard"
        tags=[TAG_MAP.get(t,t.title()) for t in p.get("tags",[]) if isinstance(t,str)]
        rows.append(row("cf",f"{cid}{index}",name,f"https://codeforces.com/problemset/problem/{cid}/{index}",tags,level))
    if not rows: raise ValueError("empty Codeforces feed")
    return rows
class CSESParser(HTMLParser):
    def __init__(self):super().__init__(convert_charrefs=True);self.group="";self.heading=None;self.link=None;self.rows=[]
    def handle_starttag(self,tag,attrs):
        if tag=="h2":self.heading=[]
        if tag=="a":
            url=dict(attrs).get("href","");m=re.fullmatch(r"(?:https://(?:www\.)?cses\.fi)?/problemset/task/(\d+)/?",url)
            if m:self.link=(m.group(1),[])
    def handle_endtag(self,tag):
        if tag=="h2" and self.heading is not None:self.group=" ".join(self.heading).strip();self.heading=None
        if tag=="a" and self.link:
            k,parts=self.link;title=" ".join("".join(parts).split());self.link=None
            if title:self.rows.append(row("cs",k,title,f"https://cses.fi/problemset/task/{k}/",CSES_TAGS.get(self.group.lower(),[self.group] if self.group else [])))
    def handle_data(self,data):
        if self.heading is not None:self.heading.append(data)
        if self.link:self.link[1].append(data)
def cses(html=None):
    base="https://cses.fi";url=base+"/problemset/list/"
    if html is None:
        rp=urllib.robotparser.RobotFileParser()
        try:rp.parse(request(base+"/robots.txt").splitlines())
        except urllib.error.HTTPError as e:
            if e.code!=404:raise
            rp.parse([])
        if not rp.can_fetch(UA,url):raise PermissionError("robots.txt disallows public task list")
        html=request(url,{"Accept":"text/html"})
    p=CSESParser();p.feed(html)
    if not p.rows:raise ValueError("no public CSES task links found")
    return p.rows
def github(data=None):
    if data is None:
        params=urllib.parse.urlencode({"q":"topic:algorithms topic:data-structures stars:>100 archived:false","sort":"updated","per_page":50})
        headers={"Accept":"application/vnd.github+json","X-GitHub-Api-Version":"2022-11-28"}
        if os.getenv("GITHUB_TOKEN"):headers["Authorization"]="Bearer "+os.environ["GITHUB_TOKEN"]
        data=json.loads(request("https://api.github.com/search/repositories?"+params,headers))
    out=[]
    for p in data.get("items",[]):
        n=p.get("full_name","")
        if p.get("private") or not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+",n):continue
        tags=["Data Structures","Algorithms"]+[x.replace("-"," ").title() for x in p.get("topics",[]) if isinstance(x,str)]
        if p.get("language"):tags.append(p["language"])
        out.append(row("gh",n,n,"https://github.com/"+n,tags,"Resource","resource"))
    if not out:raise ValueError("empty GitHub search result")
    return out
ADAPTERS={"cf":codeforces,"cs":cses,"gh":github}
def load_previous():
    try:return json.loads(OUT.read_text())
    except (OSError,ValueError):return {"version":1,"sources":{},"generatedAt":None}
def collect(previous, adapters=ADAPTERS):
    stamp=now();sources={};old=previous.get("sources",{})
    with ThreadPoolExecutor(max_workers=3) as pool:
        pending={k:pool.submit(fn) for k,fn in adapters.items()}
        for k in SOURCE_NAMES:
            was=old.get(k,{})
            if k not in pending:
                sources[k]={"status":"bundled","lastAttempt":None,"lastSuccess":None,"detail":"Curated index only; no supported public full-catalog feed configured.","rows":[]}
                continue
            try:
                rows=pending[k].result()
                by_url={r["url"]:r for r in rows}
                sources[k]={"status":"updated","lastAttempt":stamp,"lastSuccess":stamp,"detail":"Public metadata refresh successful"+("; limited search, not all GitHub repositories" if k=="gh" else ""),"rows":list(by_url.values())}
            except Exception as e:
                # Error types only: don't log URL credentials or server HTML.
                sources[k]={"status":"stale" if was.get("rows") else "unavailable","lastAttempt":stamp,"lastSuccess":was.get("lastSuccess"),"detail":"Public source unavailable ("+type(e).__name__+"); last good catalog retained.","rows":was.get("rows",[])}
    return {"version":1,"generatedAt":stamp,"sources":sources}
if __name__=="__main__":
    result=collect(load_previous())
    tmp=OUT.with_suffix(".tmp")
    tmp.write_text(json.dumps(result,ensure_ascii=False,separators=(",",":"))+"\n",encoding="utf8")
    tmp.replace(OUT)
    for key,value in result["sources"].items(): print(key,value["status"],len(value["rows"]))
