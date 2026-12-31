import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
import path from 'node:path';
const app=new URL('../app/',import.meta.url);
const html=fs.readFileSync(new URL('index.html',app),'utf8');
const elements=new Map();
const memory=new Map();
function element(id){return {id,innerHTML:'',textContent:'',value:'',dataset:{},classList:{toggle(){},add(){},remove(){}},setAttribute(){},addEventListener(){},showModal(){},close(){},append(){},replaceChildren(){},focus(){},scrollIntoView(){},click(){}}}
for(const m of html.matchAll(/id="([^"]+)"/g))elements.set(m[1],element(m[1]));
const selectors={'.sidebar':element('sidebar'),'.results-section':element('results'),'.nav':element('nav')};
const doc={querySelector(s){if(s.startsWith('#'))return elements.get(s.slice(1));return selectors[s]},querySelectorAll(){return []},getElementById(id){return elements.get(id)},addEventListener(){},createElement(){return element('dynamic')}};
const win={scrollTo(){},matchMedia(){return {matches:false,addEventListener(){}}},addEventListener(){},isSecureContext:true};
const context=vm.createContext({document:doc,window:win,navigator:{},localStorage:{getItem:k=>memory.get(k)??null,setItem:(k,v)=>memory.set(k,v)},URL,console,crypto:globalThis.crypto,setTimeout:()=>0,clearTimeout(){},confirm:()=>true,Blob,location:{reload(){}}});
for(const f of ['catalog.js','app.js','practice.js','local-ai.js'])vm.runInContext(fs.readFileSync(new URL(f,app),'utf8'),context,{filename:f});
const run=s=>vm.runInContext(s,context);
assert.equal(elements.get('stat-count').textContent,180+run('officialSeed.length'));
assert.equal(run('officialSeed.length'),2304);
assert.equal(elements.get('source-count').textContent,13);
assert.equal(elements.get('stat-platforms').textContent,13);
assert.equal(run('catalog.length'),198);
run("doSearch('Binary Search')");assert.match(elements.get('results-title').textContent,/Binary Search/);assert.ok(run('filtered().length')>0);
assert.ok(run("filtered().every(p=>p.tags.includes('Binary Search')||norm(p.title).includes('binary search'))"));
run("saveItem(filtered()[0]); setManual(filtered()[0],'solved');");assert.ok(JSON.parse(memory.get('ca-saved')));assert.ok(Object.keys(JSON.parse(memory.get('ca-solved'))).length);
run("showView('profiles')");assert.match(elements.get('profile-grid').innerHTML,/Import solved question links/);
assert.equal(run("Object.keys(parseImported('lc','https://leetcode.com/problems/two-sum/ https://example.org/problems/x')).length"),1);
assert.ok(run("applyHourlySnapshot({version:1,generatedAt:'2026-12-30T18:00:00Z',sources:{cf:{status:'updated',rows:[{id:'cf:test',source:'cf',title:'Fixture',url:'https://codeforces.com/problemset/problem/99999/A',difficulty:'Easy',tags:['Binary Search'],kind:'problem'}]}}})"));assert.ok(run("allItems().some(x=>x.id==='cf:test')"));run(`applyHourlySnapshot({version:1,generatedAt:'2026-12-30T18:01:00Z',sources:{
 lc:{status:'community',detail:'GitHub community discovery, not direct',rows:[{id:'lc:two-sum',source:'lc',title:'Two Sum',url:'https://leetcode.com/problems/two-sum/',difficulty:'Unrated',tags:[],kind:'problem',origin:'Community link · example/repo'},{id:'lc:community:example/repo',source:'lc',title:'example/repo',url:'https://github.com/example/repo',difficulty:'Resource',tags:[],kind:'resource',origin:'Community repository · GitHub'}]},
 li:{status:'community',rows:[{id:'li:community:example/repo',source:'li',title:'example/repo',url:'https://github.com/example/repo',difficulty:'Resource',tags:[],kind:'resource',origin:'Community repository · GitHub'}]}
}})`);
assert.equal(run("allItems().find(x=>x.source==='lc'&&x.title==='Two Sum').difficulty"),'Easy');
assert.equal(run("allItems().filter(x=>x.url==='https://github.com/example/repo').length"),2);
run("renderLiveStatus()");assert.match(elements.get('live-status').innerHTML,/Community updated/);
assert.match(html,/id="practice-view"/);
assert.equal(run("parse('Exercism Python Loops').platform"),'ex');
assert.equal(run("parse('Library Checker Graphs').platform"),'yl');
assert.equal(run("parse('Project Euler Math').platform"),'pe');
assert.equal(run("questionKey('ex','https://exercism.org/tracks/python/exercises/leap')"),'ex:python:leap');
assert.equal(run("questionKey('dm','https://dmoj.ca/problem/aplusb')"),'dm:aplusb');
assert.equal(run("questionKey('yu','https://yukicoder.me/problems/no/5')"),'yu:5');
assert.equal(run("questionKey('yl','https://judge.yosupo.jp/problem/aplusb')"),'yl:aplusb');
assert.equal(run("questionKey('pe','https://projecteuler.net/problem=12')"),'pe:12');
assert.equal(run("Object.keys(parseImported('pe','https://projecteuler.net/problem=12 https://evil.org/problem=12')).length"),1);
assert.ok(run("allItems().filter(p=>p.source==='ex').length>2000"));
run("doSearch('Exercism Python')");assert.ok(run("filtered().length>100 && filtered().every(p=>p.source==='ex')"));
run("applyHourlySnapshot({version:1,generatedAt:'2026-12-30T18:02:00Z',sources:{ex:{status:'updated',rows:[{id:'ex:python:sample',source:'ex',title:'New Sample',url:'https://exercism.org/tracks/python/exercises/sample',difficulty:'Easy',tags:['Python'],kind:'problem',origin:'Official Exercism catalog'}]}}})");
assert.equal(run("allItems().filter(p=>p.source==='ex').length"),1);assert.match(html,/id="ai-view"/);
assert.equal([...fs.readFileSync(new URL('practice.js',app),'utf8').matchAll(/^\['[^']+','[^']+','(?:Easy|Medium|Hard)'/gm)].length,28);
const sw=fs.readFileSync(new URL('sw.js',app),'utf8');
const handlers={};let assets,claimed=false;
const swCtx=vm.createContext({self:{location:{origin:'https://example.github.io',href:'https://example.github.io/codeatlas/sw.js'},addEventListener:(n,f)=>handlers[n]=f,skipWaiting:()=>Promise.resolve(),clients:{claim(){claimed=true;return Promise.resolve()}}},caches:{open:async()=>({addAll:async a=>{assets=a},match:async p=>({path:p,offline:true})}),keys:async()=>[],delete:async()=>true},fetch:()=>{throw Error('Offline')},URL,Request,Promise});
vm.runInContext(sw,swCtx);
let work;handlers.install({waitUntil:x=>work=x});await work;assert.equal(assets.length,12);for(const f of assets){assert.equal(f.cache,'reload');const relative=new URL(f.url).pathname.replace('/codeatlas/','');if(relative)assert.ok(fs.existsSync(new URL(relative,app)));}
handlers.activate({waitUntil:x=>work=x});await work;assert.ok(claimed);
handlers.fetch({request:{url:'https://example.github.io/codeatlas/',method:'GET',mode:'navigate'},respondWith:x=>work=x});assert.equal((await work).offline,true);
let intercepted=false;handlers.fetch({request:{url:'http://127.0.0.1:11434/api/tags',method:'GET'},respondWith:()=>intercepted=true});assert.equal(intercepted,false);
console.log('PASS: initial DOM render, starter catalog plus 2304 first-party exercises, topic search, saved/solved state, profile import, 28 exercises, shell pre-cache, offline navigation cache and API cache exclusion.');
