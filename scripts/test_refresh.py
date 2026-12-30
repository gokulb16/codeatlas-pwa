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
