import refresh_catalog as r
cf=r.codeforces({"status":"OK","result":{"problems":[{"contestId":123,"index":"A","name":"Example","rating":1000,"tags":["dp"]}]}})
assert len(cf)==1 and cf[0]["difficulty"]=="Easy" and cf[0]["tags"]==["Dynamic Programming"]
cs=r.cses('<h2>Graph Algorithms</h2><a href="/problemset/task/123/">Sample Task</a>')
assert cs[0]["tags"]==["Graphs"] and cs[0]["source"]=="cs"
gh=r.github({"items":[{"full_name":"example/algorithms","private":False,"topics":["binary-search"],"language":"Python"},{"full_name":"example/private","private":True}]})
assert len(gh)==1 and gh[0]["kind"]=="resource"
def fail():raise TimeoutError()
snapshot=r.collect({"sources":{"cf":{"rows":cf,"lastSuccess":"last-good"}}},{"cf":fail,"cs":lambda:cs,"gh":lambda:gh})
assert snapshot["sources"]["cf"]["status"]=="stale" and snapshot["sources"]["cf"]["rows"]==cf
assert snapshot["sources"]["lc"]["status"]=="bundled"
assert snapshot["sources"]["cs"]["status"]=="updated"
print("PASS: official API metadata, CSES task links, GitHub public repositories, failure retention and truthful coverage")

def fixture_repo(name,license="MIT",description="Coding interview practice",**extra):
    return {"full_name":name,"description":description,"license":{"spdx_id":license},"language":"Python",**extra}
repos={"items":[fixture_repo("example/practice"), fixture_repo("example/scraper",description="scraping API"),fixture_repo("example/private",private=True),fixture_repo("example/no-license",license="NOASSERTION")]}
fixture_links={
    "lc":"[sample](https://leetcode.com/problems/new-problem/?env=x) https://leetcode.com/problems/new-problem/description/ https://leetcode.com.evil.test/problems/fake/",
    "cc":"https://www.codechef.com/problems/TEST123?x=1",
    "hr":"https://www.hackerrank.com/challenges/array-sample/problem",
    "gfg":"https://practice.geeksforgeeks.org/problems/array-example12345/1",
}
expected={
    "lc":"https://leetcode.com/problems/new-problem/",
    "cc":"https://www.codechef.com/problems/TEST123",
    "hr":"https://www.hackerrank.com/challenges/array-sample/problem",
    "gfg":"https://www.geeksforgeeks.org/problems/array-example12345/1",
}
fixtures={}
for k,url in expected.items():
    called=[]
    def readme(p):
        called.append(p["full_name"])
        return fixture_links[k]
    rows=r.community(k,repos,readme)
    assert called==["example/practice"]
    assert len([x for x in rows if x["kind"]=="problem"])==1
    matched=[x for x in rows if x["url"]==url][0]
    assert matched["difficulty"]=="Unrated" and matched["origin"].startswith("Community link")
    assert not any("scraper" in x["url"] or "private" in x["url"] for x in rows)
    fixtures[k]=rows
def do_not_read(_):raise AssertionError("LinkedIn must not read external posts or readmes")
fixtures["li"]=r.community("li",{"items":[fixture_repo("example/linkedin-coding-interview"),fixture_repo("example/linkedin-jobs",description="Job listings")]},do_not_read)
assert len(fixtures["li"])==1 and fixtures["li"][0]["kind"]=="resource" and fixtures["li"][0]["url"].startswith("https://github.com/")
assert r.community_problem_links("li","https://linkedin.com/posts/example","example/practice")==[]
assert set(r.ADAPTERS)==set(r.SOURCE_NAMES)
updated=r.collect({"sources":{}},{k:(lambda rows=v:rows) for k,v in {"cf":cf,"cs":cs,"gh":gh,**fixtures}.items()})
assert all(updated["sources"][k]["status"]=="community" for k in fixtures)
assert all(updated["sources"][k]["lastSuccess"] for k in fixtures)
stale=r.collect(updated,{"lc":fail})
assert stale["sources"]["lc"]["status"]=="stale" and stale["sources"]["lc"]["rows"]==fixtures["lc"]
print("PASS: all 5 community adapters, appropriate attribution, license controls, strict URL parsing, no LinkedIn content requests, and failure retention")

# New official API and first-party manifest adapters.
dmoj_pages={
 1:{"data":{"page_index":1,"has_more":True,"objects":[{"code":"a","name":"Array Sum","points":3,"types":["data structures"],"group":"Training","is_public":True},{"code":"private","name":"Private","is_public":False}]}},
 2:{"data":{"page_index":2,"has_more":False,"objects":[{"code":"b","name":"Graph Paths","points":20,"types":["graphs"]},{"code":"a","name":"Duplicate"}]}}
}
dm=r.dmoj(lambda page:dmoj_pages[page])
assert len(dm)==2 and dm[0]["difficulty"]=="Easy" and dm[1]["difficulty"]=="Hard"
assert dm[1]["url"]=="https://dmoj.ca/problem/b" and "Graphs" in dm[1]["tags"]
try:
    r.dmoj(lambda page:{"data":{"page_index":1,"has_more":True,"objects":[]}})
    raise AssertionError("invalid page should fail closed")
except ValueError:pass
yu=r.yukicoder([{"No":123,"Title":"Example","Level":2.5,"Tags":"math, graph"},{"No":0,"Title":"Hidden"}])
assert len(yu)==1 and yu[0]["difficulty"]=="Medium" and yu[0]["url"]=="https://yukicoder.me/problems/no/123"
ex=r.exercism_track("python",{"slug":"python","active":True,"exercises":{
  "practice":[{"slug":"example","name":"Example","difficulty":7,"practices":["for-loops"],"status":"active"},{"slug":"retired","name":"Retired","status":"deprecated"}],
  "concept":[{"slug":"intro","name":"Intro","concepts":["lists"],"status":"beta"},{"slug":"draft","name":"Draft","status":"wip"}]}})
assert len(ex)==2 and ex[0]["id"]=="ex:python:example" and ex[0]["difficulty"]=="Medium" and "Loops" in ex[0]["tags"]
assert ex[1]["difficulty"]=="Unrated" and "Arrays" in ex[1]["tags"]
ex_all=r.exercism(lambda track:{"slug":track,"active":True,"exercises":{"practice":[{"slug":"sample","name":"Sample","difficulty":1}]}})
assert len(ex_all)==len(r.EXERCISM_TRACKS)==16 and len({p["url"] for p in ex_all})==16
yl=r.library_checker('[[categories]]\nname="Graph"\nproblems=["shortest_path","bad/path"]')
assert len(yl)==1 and yl[0]["tags"]==["Graphs"] and yl[0]["url"]=="https://judge.yosupo.jp/problem/shortest_path"
def euler_html(ids):
    return ''.join(f'<a href="problem={n}">Task {n}</a>' for n in ids)
pe=r.project_euler(lambda url:euler_html(range(51,61)) if url.endswith("recent") else euler_html(range(1,51)))
assert len(pe)==60 and pe[0]["url"]=="https://projecteuler.net/problem=51"
try:
    r.project_euler(lambda url:(_ for _ in ()).throw(AssertionError("must not fetch")),allowed=lambda url:False)
    raise AssertionError("robots policy must be enforced")
except PermissionError:pass
s=r.collect({"sources":{"dm":{"rows":dm,"lastSuccess":"last-good"}}},{"dm":fail,"yu":lambda:yu,"ex":lambda:ex,"yl":lambda:yl,"pe":lambda:pe})
assert s["sources"]["dm"]["status"]=="stale" and s["sources"]["dm"]["rows"]==dm
for source in ("yu","ex","yl","pe"):
    assert s["sources"][source]["status"]=="updated" and s["sources"][source]["rows"]
print("PASS: five new direct/official sources, bot-policy checks, pagination, language tags, difficulty, active-only exercises and last-good retention")
