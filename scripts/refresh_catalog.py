"""Collect public metadata only. Keep the last good row set on source failures."""
import base64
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
# Restricted platforms: discover independently authored GitHub community resources.
# Never connect to these platforms, their private APIs, proxies or scraped datasets.
COMMUNITY_QUERIES={
    "lc":"topic:leetcode stars:>=5 archived:false fork:false",
    "cc":"topic:codechef stars:>=3 archived:false fork:false",
    "hr":"topic:hackerrank stars:>=3 archived:false fork:false",
    "gfg":"topic:geeksforgeeks stars:>=3 archived:false fork:false",
    "li":"linkedin interview in:name,description stars:>=1 archived:false fork:false",
}
# Only read link lists from explicitly permissively licensed repositories.
LINK_LICENSES={"MIT","Apache-2.0","BSD-2-Clause","BSD-3-Clause","ISC","CC0-1.0","Unlicense"}
LINK_RULES={
    "lc":({"leetcode.com","www.leetcode.com"},r"/problems/([a-z0-9-]+)/?(?:description/?|solutions/?|editorial/?)?","https://leetcode.com/problems/{}/"),
    "cc":({"codechef.com","www.codechef.com"},r"/problems/([A-Za-z0-9_]+)/?","https://www.codechef.com/problems/{}"),
    "hr":({"hackerrank.com","www.hackerrank.com"},r"/challenges/([a-z0-9_-]+)/?(?:problem/?)?","https://www.hackerrank.com/challenges/{}/problem"),
    "gfg":({"geeksforgeeks.org","www.geeksforgeeks.org","practice.geeksforgeeks.org"},r"/problems/([a-z0-9_-]+)/?(?:1/?)?","https://www.geeksforgeeks.org/problems/{}/1"),
}
BLOCK_REPO=re.compile(r"\b(scrap(?:e[rs]?|ing)|crawl(?:er|ing)?|reverse[- ]engineer|mirror|dump|dataset|automation|bot|api wrapper)\b",re.I)
REPO_NAME=re.compile(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+")
def github_json(path, params=None):
    headers={"Accept":"application/vnd.github+json","X-GitHub-Api-Version":"2022-11-28"}
    if os.getenv("GITHUB_TOKEN"):headers["Authorization"]="Bearer "+os.environ["GITHUB_TOKEN"]
    url="https://api.github.com"+path+("?" + urllib.parse.urlencode(params) if params else "")
    return json.loads(request(url,headers))
def eligible_repo(p, source):
    n=p.get("full_name","")
    if not REPO_NAME.fullmatch(n) or p.get("private") or p.get("archived") or p.get("fork"):return False
    terms=(n+" "+str(p.get("description") or "")).replace("_"," ").replace("-"," ")
    if BLOCK_REPO.search(terms):return False
    if source=="li" and not re.search(r"\b(cod(?:e|ing)|programming|algorithm\w*|software|technical|dsa|developer|engineer\w*)\b",terms,re.I):return False
    return True
def community_problem_links(source, markdown, repo):
    """Only original outbound URLs. No copied problem statements or descriptions."""
    if source not in LINK_RULES:return []
    hosts,path_pattern,template=LINK_RULES[source]
    links={}
    for match in re.finditer(r"https?://[^\s<>\[\]()\"'\\]+",markdown):
        try:
            u=urllib.parse.urlsplit(match.group().rstrip(".,;"))
            if u.hostname not in hosts or u.username or u.password or u.port is not None:continue
            m=re.fullmatch(path_pattern,u.path,re.I)
            if not m:continue
            key=m.group(1).upper() if source=="cc" else m.group(1).lower()
            url=template.format(key)
            # The title is derived from the URL, not copied from the platform.
            title=key if source=="cc" else re.sub(r"\d{4,}$","",key).strip("-_").replace("-"," ").replace("_"," ").title()
            if not title:continue
            item=row(source,key,title,url,[],"Unrated")
            item["origin"]="Community link · "+repo
            links[url]=item
            if len(links)>=600:break
        except (ValueError,UnicodeError):continue
    return list(links.values())
def community(source, data=None, readme_fetch=None):
    """Bounded official GitHub repository discovery. No target-site requests."""
    if data is None:
        data=github_json("/search/repositories",{"q":COMMUNITY_QUERIES[source],"sort":"updated","order":"desc","per_page":35})
    if not isinstance(data.get("items"),list):raise ValueError("invalid GitHub search")
    repos=[p for p in data["items"] if eligible_repo(p,source)]
    if not repos:raise ValueError("no eligible community repositories")
    def readme(p):
        if readme_fetch is not None:return readme_fetch(p)
        result=github_json("/repos/"+p["full_name"]+"/readme")
        if result.get("encoding")!="base64" or not isinstance(result.get("content"),str):return ""
        if len(result["content"])>800000:return ""
        return base64.b64decode(result["content"]).decode("utf8",errors="replace")
    found={}
    # Resources remain actionable even if a repository has no linked problem index.
    for p in repos[:20]:
        n=p["full_name"]
        tags=["Algorithms","Data Structures"] if source!="li" else ["Interview Preparation","Coding"]
        if p.get("language") and isinstance(p["language"],str):tags.append(p["language"])
        item=row(source,"community:"+n,n,"https://github.com/"+n,tags,"Resource","resource")
        item["origin"]="Community repository · GitHub"
        found[item["url"]]=item
    if source!="li":
        readable=[p for p in repos if (p.get("license") or {}).get("spdx_id") in LINK_LICENSES][:8]
        for p in readable:
            try:
                for item in community_problem_links(source,readme(p),p["full_name"]):
                    found.setdefault(item["url"],item)
            except (OSError,ValueError,TypeError,KeyError):continue
            if len(found)>=2000:break
    return list(found.values())[:2000]

ADAPTERS={"cf":codeforces,"cs":cses,"gh":github,**{k:(lambda source=k:community(source)) for k in COMMUNITY_QUERIES}}
def load_previous():
    try:return json.loads(OUT.read_text())
    except (OSError,ValueError):return {"version":1,"sources":{},"generatedAt":None}
def collect(previous, adapters=ADAPTERS):
    stamp=now();sources={};old=previous.get("sources",{})
    with ThreadPoolExecutor(max_workers=8) as pool:
        pending={k:pool.submit(fn) for k,fn in adapters.items()}
        for k in SOURCE_NAMES:
            was=old.get(k,{})
            if k not in pending:
                sources[k]={"status":"bundled","lastAttempt":None,"lastSuccess":None,"detail":"Curated index only; no supported public full-catalog feed configured.","rows":[]}
                continue
            try:
                rows=pending[k].result()
                by_url={r["url"]:r for r in rows}
                if k in COMMUNITY_QUERIES:
                    problems=sum(x["kind"]=="problem" for x in by_url.values())
                    resources=len(by_url)-problems
                    detail=(f"Hourly GitHub community discovery: {problems} problem links, {resources} community repositories. "
                            "Not a direct or complete platform catalog; links may become outdated.")
                    if k=="li":detail="Hourly GitHub discovery of independently authored LinkedIn interview-preparation resources. No LinkedIn posts or account data are fetched."
                    sources[k]={"status":"community","lastAttempt":stamp,"lastSuccess":stamp,"detail":detail,"rows":list(by_url.values())}
                else:
                    sources[k]={"status":"updated","lastAttempt":stamp,"lastSuccess":stamp,"detail":"Public metadata refresh successful"+("; limited search, not all GitHub repositories" if k=="gh" else ""),"rows":list(by_url.values())}
            except Exception as e:
                # Error types only: don't log URL credentials or server HTML.
                sources[k]={"status":"stale" if was.get("rows") else "unavailable","lastAttempt":stamp,"lastSuccess":was.get("lastSuccess"),"detail":("Community discovery" if k in COMMUNITY_QUERIES else "Public source")+" unavailable ("+type(e).__name__+"); last good catalog retained.","rows":was.get("rows",[])}
    return {"version":1,"generatedAt":stamp,"sources":sources}
if __name__=="__main__":
    result=collect(load_previous())
    tmp=OUT.with_suffix(".tmp")
    tmp.write_text(json.dumps(result,ensure_ascii=False,separators=(",",":"))+"\n",encoding="utf8")
    tmp.replace(OUT)
    for key,value in result["sources"].items(): print(key,value["status"],len(value["rows"]))
