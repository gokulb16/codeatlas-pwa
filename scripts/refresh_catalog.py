"""Collect public metadata only. Keep the last good row set on source failures."""
import base64
import datetime as dt
import json
import os
import pathlib
import re
import time
import tomllib
import urllib.error
import urllib.parse
import urllib.request
import urllib.robotparser
from html.parser import HTMLParser
from concurrent.futures import ThreadPoolExecutor

ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT = ROOT / "app/catalog-snapshot.json"
UA = "CodeAtlasCatalog/1.0 (public metadata index; contact repository maintainer)"
SOURCE_NAMES = {"lc":"LeetCode","cc":"CodeChef","hr":"HackerRank","cf":"Codeforces","gfg":"GeeksforGeeks","gh":"GitHub","li":"LinkedIn","cs":"CSES","dm":"DMOJ","yu":"yukicoder","ex":"Exercism","yl":"Library Checker","pe":"Project Euler"}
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

# Official first-party metadata feeds; no statements, submissions or account data.
EXERCISM_TRACKS = {
    "python":"Python","c":"C","cpp":"C++","java":"Java","javascript":"JavaScript",
    "typescript":"TypeScript","csharp":"C#","go":"Go","rust":"Rust","ruby":"Ruby",
    "swift":"Swift","kotlin":"Kotlin","php":"PHP","bash":"Bash","elixir":"Elixir","haskell":"Haskell"
}
EXERCISE_TAGS = {
    "lists":"Arrays","arrays":"Arrays","slices":"Arrays","strings":"Strings",
    "maps":"Hashing","dicts":"Hashing","dictionaries":"Hashing","sets":"Hashing",
    "for-loops":"Loops","while-loops":"Loops","conditionals":"Conditionals",
    "classes":"Classes and Objects","classes-and-objects":"Classes and Objects",
    "functions":"Functions","recursion":"Recursion","sorting":"Sorting",
}
DIRECT_DETAILS = {
    "dm":"Official DMOJ public API v2, all returned public pages; difficulty based on approximate problem-point bands.",
    "yu":"Official yukicoder public problem-list API; titles may be in Japanese; star ratings mapped to difficulty bands.",
    "ex":"Official Exercism track manifests via GitHub. Active practice and concept exercises across 16 selected language tracks; not every Exercism track.",
    "yl":"Official Library Checker category manifest via GitHub; names derived from problem IDs, difficulty unrated.",
    "pe":"Project Euler public archive and recent problem links, respecting robots.txt; titles only, unrated."
}
def repo_manifest(repo, path):
    result=github_json("/repos/"+repo+"/contents/"+path)
    if result.get("encoding")!="base64" or not isinstance(result.get("content"),str):
        raise ValueError("invalid official manifest")
    return base64.b64decode(result["content"]).decode("utf8")

def exercism_track(track, data):
    if data.get("slug")!=track or not data.get("active") or not isinstance(data.get("exercises"),dict):
        raise ValueError("invalid or inactive Exercism track")
    rows=[]
    for kind in ("practice","concept"):
        entries=data["exercises"].get(kind,[])
        if not isinstance(entries,list):raise ValueError("invalid exercise list")
        for ex in entries:
            if ex.get("status","active") not in ("active","beta"):continue
            slug=ex.get("slug","");name=ex.get("name")
            if not isinstance(slug,str) or not re.fullmatch(r"[a-z0-9-]+",slug) or not isinstance(name,str) or not name.strip():continue
            d=ex.get("difficulty")
            level="Unrated" if not isinstance(d,(int,float)) or not 1<=d<=10 else "Easy" if d<=3 else "Medium" if d<=7 else "Hard"
            concepts=ex.get("practices" if kind=="practice" else "concepts",[])
            tags=[EXERCISM_TRACKS[track]]+[EXERCISE_TAGS.get(t,t.replace("-"," ").title()) for t in concepts if isinstance(t,str)]
            if kind=="concept":tags.append("Programming Fundamentals")
            item=row("ex",track+":"+slug,name,f"https://exercism.org/tracks/{track}/exercises/{slug}",tags,level)
            item["origin"]="Official Exercism catalog · "+EXERCISM_TRACKS[track]
            rows.append(item)
    if not rows:raise ValueError("empty Exercism track")
    return rows

def exercism(fetch=None):
    fetch=fetch or (lambda track:json.loads(repo_manifest("exercism/"+track,"config.json")))
    rows=[]
    for track in EXERCISM_TRACKS:
        rows.extend(exercism_track(track,fetch(track)))
    return rows

LIBRARY_TAGS={"Sample":["Math"],"Data Structure":["Data Structures"],"Graph":["Graphs"],"Tree":["Trees"],
              "Convolution":["Math"],"Number Theory":["Number Theory","Math"],"Polynomial":["Math"],
              "Set Power Series":["Math"],"Enumerative Combinatorics":["Math"],"Linear Algebra":["Matrix","Math"],
              "String":["Strings"],"Geometry":["Math","Geometry"],"Big Integer":["Math"]}
def library_checker(data=None):
    data=data if data is not None else repo_manifest("yosupo06/library-checker-problems","categories.toml")
    parsed=tomllib.loads(data)
    rows=[]
    for group in parsed["categories"]:
        category=group["name"]
        for slug in group["problems"]:
            if not isinstance(slug,str) or not re.fullmatch(r"[a-z0-9_]+",slug):continue
            tags=LIBRARY_TAGS.get(category,[category])
            item=row("yl",slug,slug.replace("_"," ").title(),f"https://judge.yosupo.jp/problem/{slug}",tags)
            item["origin"]="Official Library Checker catalog"
            rows.append(item)
    if not rows:raise ValueError("empty Library Checker manifest")
    return rows

def dmoj(fetch=None, pace=None):
    if fetch is None:
        fetch=lambda page:json.loads(request("https://dmoj.ca/api/v2/problems?"+urllib.parse.urlencode({"page":page})))
        pace=pace or (lambda:time.sleep(1))
    pace=pace or (lambda:None)
    rows=[];seen=set();started=time.monotonic()
    for page in range(1,41):  # bounded, fail rather than publish a truncated catalog
        if time.monotonic()-started>180:raise TimeoutError("DMOJ pagination deadline")
        if page>1:pace()
        result=fetch(page)
        if result.get("error") or not isinstance(result.get("data"),dict):raise ValueError("invalid DMOJ response")
        data=result["data"];items=data.get("objects")
        if data.get("page_index")!=page or not isinstance(items,list) or not isinstance(data.get("has_more"),bool):
            raise ValueError("invalid DMOJ page")
        for p in items:
            code=p.get("code","");name=p.get("name")
            if not isinstance(code,str) or not re.fullmatch(r"[a-zA-Z0-9_-]+",code) or not isinstance(name,str) or not name.strip():continue
            if p.get("is_public") is False or p.get("is_organization_private") is True:continue
            if code in seen:continue
            seen.add(code)
            points=p.get("points")
            level="Unrated" if not isinstance(points,(int,float)) or points<0 else "Easy" if points<=5 else "Medium" if points<=15 else "Hard"
            tags=[TAG_MAP.get(t.lower(),t) for t in p.get("types",[]) if isinstance(t,str)]
            if isinstance(p.get("group"),str):tags.append(p["group"])
            rows.append(row("dm",code,name,f"https://dmoj.ca/problem/{code}",tags,level))
        if not data["has_more"]:
            if not rows:raise ValueError("empty DMOJ feed")
            return rows
    raise ValueError("DMOJ page limit reached")

def yukicoder(data=None):
    data=data if data is not None else json.loads(request("https://yukicoder.me/api/v1/problems"))
    if not isinstance(data,list):raise ValueError("invalid yukicoder feed")
    rows=[]
    for p in data:
        num=p.get("No");title=p.get("Title")
        if not isinstance(num,int) or num<=0 or p.get("IsPublic") is False or not isinstance(title,str) or not title.strip():continue
        difficulty=p.get("Level",p.get("Difficulty"))
        level="Unrated" if not isinstance(difficulty,(int,float)) or difficulty<=0 else "Easy" if difficulty<=2 else "Medium" if difficulty<=3.5 else "Hard"
        tags=p.get("Tags",[])
        if isinstance(tags,str):tags=[s.strip() for s in re.split(r"[,;]",tags) if s.strip()]
        if not isinstance(tags,list):tags=[]
        rows.append(row("yu",num,title,f"https://yukicoder.me/problems/no/{num}",tags,level))
    if not rows:raise ValueError("empty yukicoder feed")
    return rows

class EulerParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True);self.link=None;self.rows=[]
    def handle_starttag(self, tag, attrs):
        if tag=="a":
            href=dict(attrs).get("href","")
            m=re.fullmatch(r"(?:https://projecteuler\.net/|/)?problem=(\d+)",href)
            if m:self.link=(m.group(1),[])
    def handle_data(self,data):
        if self.link:self.link[1].append(data)
    def handle_endtag(self,tag):
        if tag=="a" and self.link:
            key,parts=self.link;self.link=None
            name=" ".join("".join(parts).split())
            if name and not name.isdigit():
                self.rows.append(row("pe",key,name,f"https://projecteuler.net/problem={key}",["Math"]))
def euler_links(html):
    parser=EulerParser();parser.feed(html);return parser.rows
def project_euler(fetch=None,allowed=None,pace=None):
    base="https://projecteuler.net/"
    if fetch is None:
        rp=urllib.robotparser.RobotFileParser()
        try:rp.parse(request(base+"robots.txt").splitlines())
        except urllib.error.HTTPError as e:
            if e.code!=404:raise
            rp.parse([])
        allowed=lambda url:rp.can_fetch(UA,url)
        fetch=lambda url:request(url,{"Accept":"text/html"})
        pace=pace or (lambda:time.sleep(1))
    allowed=allowed or (lambda url:True);pace=pace or (lambda:None)
    def page(url):
        if not allowed(url):raise PermissionError("robots.txt disallows metadata index")
        results=euler_links(fetch(url))
        if not results:raise ValueError("empty Project Euler archive page")
        return results
    recent=page(base+"recent")
    # The recent list identifies the highest published problem number.
    # Archives show the preceding problems in pages of 50; only index pages are read.
    last=max(int(p["id"].split(":")[1]) for p in recent)
    pages=max(1,(last-len(recent)+49)//50)
    if pages>40:raise ValueError("Project Euler archive page limit reached")
    rows=list(recent);started=time.monotonic()
    for n in range(1,pages+1):
        if time.monotonic()-started>180:raise TimeoutError("Project Euler pagination deadline")
        pace()
        rows.extend(page(base+"archives"+("" if n==1 else ";page="+str(n))))
    found={p["url"]:p for p in rows}
    if len(found)<last:raise ValueError("incomplete Project Euler archive")
    return list(found.values())

ADAPTERS={"cf":codeforces,"cs":cses,"gh":github,"dm":dmoj,"yu":yukicoder,"ex":exercism,"yl":library_checker,"pe":project_euler,**{k:(lambda source=k:community(source)) for k in COMMUNITY_QUERIES}}
def load_previous():
    try:return json.loads(OUT.read_text())
    except (OSError,ValueError):return {"version":1,"sources":{},"generatedAt":None}
def collect(previous, adapters=ADAPTERS):
    stamp=now();sources={};old=previous.get("sources",{})
    with ThreadPoolExecutor(max_workers=13) as pool:
        pending={k:pool.submit(fn) for k,fn in adapters.items()}
        for k in SOURCE_NAMES:
            was=old.get(k,{})
            if k not in pending:
                sources[k]={"status":"bundled","lastAttempt":None,"lastSuccess":None,"detail":"Curated index only; no supported public full-catalog feed configured.","rows":[]}
                continue
            try:
                rows=pending[k].result()
                by_url={r["url"]:r for r in rows}
                if not by_url:raise ValueError("empty catalog")
                if k in COMMUNITY_QUERIES:
                    problems=sum(x["kind"]=="problem" for x in by_url.values())
                    resources=len(by_url)-problems
                    detail=(f"Hourly GitHub community discovery: {problems} problem links, {resources} community repositories. "
                            "Not a direct or complete platform catalog; links may become outdated.")
                    if k=="li":detail="Hourly GitHub discovery of independently authored LinkedIn interview-preparation resources. No LinkedIn posts or account data are fetched."
                    sources[k]={"status":"community","lastAttempt":stamp,"lastSuccess":stamp,"detail":detail,"rows":list(by_url.values())}
                else:
                    sources[k]={"status":"updated","lastAttempt":stamp,"lastSuccess":stamp,"detail":DIRECT_DETAILS.get(k,"Public metadata refresh successful"+("; limited search, not all GitHub repositories" if k=="gh" else "")),"rows":list(by_url.values())}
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
