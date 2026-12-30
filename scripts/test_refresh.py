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
