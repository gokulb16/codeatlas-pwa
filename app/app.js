'use strict';
const $=s=>document.querySelector(s), $$=s=>[...document.querySelectorAll(s)];
const esc=s=>String(s??'').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;').replaceAll("'",'&#39;');
const norm=s=>String(s??'').toLowerCase().replace(/c\+\+/g,'cplusplus').replace(/c#/g,'csharp').replace(/[^a-z0-9]+/g,' ').trim();
const read=(k,d)=>{try{return JSON.parse(localStorage.getItem('ca-'+k))??d}catch{return d}};
const write=(k,v)=>{try{localStorage.setItem('ca-'+k,JSON.stringify(v));return true}catch{return false}};
const safeURL=u=>{try{let x=new URL(u);return x.protocol==='https:'?x.href:null}catch{return null}};
const openLink=(url,content,cl='')=>safeURL(url)?'<a class="'+cl+'" href="'+esc(url)+'" target="_blank" rel="noopener noreferrer">'+content+'</a>':content;
const src=id=>sources.find(s=>s.id===id)||sources[0];
const mark=id=>{const s=src(id);return '<span class="source-mark" style="--source:'+s.color+'">'+esc(s.mark)+'</span>'};
const storage={saved:read('saved',{}),solved:read('solved',{}),profiles:read('profiles',{}),custom:read('custom',[])};
let live=[],github=[],liveBySource={},liveStatus={},liveCache=new Map(),searchEpoch=0,searchAbort=null,query='',selected='all',view='explore',limit=50,expanded=false,currentPlan=[],cfState='',ghState='',searching=false;
const fullCatalog={};let catalogDB=null,renderMemo=null,scoreMemo=null,renderTimer=null;
const progressProviders={cf:'All available public accepted submissions (paginated).',lc:'Public recent accepted questions; full history may require import.',cc:'Public accepted submission pages; course-only history may be missing.',hr:'Public solved challenge pages; some histories are incomplete.',gfg:'Public solved question list.'};
storage.history=read('profile-history',{});
storage.imported=read('imported-history',{});
storage.unsolved=read('manual-unsolved',{});
const activeSync={},syncMessages={};let dirtyProgress=true,localSolvedKeys=new Set(),progressLimit=40,progressViewFilter='solved';
function questionKey(source,url){
 try{let u=new URL(url),path=u.pathname,m;
  if(source==='lc'&&(m=path.match(/^\/problems\/([a-z0-9-]+)/i)))return 'lc:'+m[1].toLowerCase();
  if(source==='cc'&&(m=path.match(/\/problems\/([a-z0-9_-]+)/i)))return 'cc:'+m[1].toUpperCase();
  if(source==='hr'&&(m=path.match(/\/challenges\/([a-z0-9_-]+)/i)))return 'hr:'+m[1].toLowerCase();
  if(source==='cf'){
   m=path.match(/\/(?:problemset\/problem\/(\d+)\/|contest\/(\d+)\/problem\/)([a-z0-9]+)/i);
   if(m)return 'cf:'+(m[1]||m[2])+m[3].toUpperCase();
  }
  if(source==='gfg'&&(m=path.match(/^\/problems\/([a-z0-9_-]+)/i)))return 'gfg:'+m[1].toLowerCase();
  if(source==='cs'&&(m=path.match(/^\/problemset\/task\/(\d+)/)))return 'cs:'+m[1];
  if(source==='dm'&&u.hostname==='dmoj.ca'&&(m=path.match(/^\/problem\/([a-z0-9_-]+)\/?$/i)))return 'dm:'+m[1];
  if(source==='yu'&&u.hostname==='yukicoder.me'&&(m=path.match(/^\/problems\/no\/(\d+)\/?$/)))return 'yu:'+m[1];
  if(source==='ex'&&u.hostname==='exercism.org'&&(m=path.match(/^\/tracks\/([a-z0-9-]+)\/exercises\/([a-z0-9-]+)(?:\/[^/]+)?\/?$/)))return 'ex:'+m[1]+':'+m[2];
  if(source==='yl'&&u.hostname==='judge.yosupo.jp'&&(m=path.match(/^\/problem\/([a-z0-9_]+)\/?$/)))return 'yl:'+m[1];
  if(source==='pe'&&u.hostname==='projecteuler.net'&&(m=path.match(/^\/problem=(\d+)\/?$/)))return 'pe:'+m[1];
 }catch{}
 return '';
}
function currentHistory(id){let h=storage.history?.[id];return h&&h.handle===storage.profiles[id]?h:null}
function currentImport(id){let h=storage.imported?.[id];return h&&h.handle===(storage.profiles[id]||'')?h:null}
function progressInfo(p){
 if(p.kind!=='problem')return {status:'resource',reason:'Learning resource'};
 let k=questionKey(p.source,p.url);
 if(dirtyProgress){localSolvedKeys=new Set(Object.values(storage.solved).map(x=>questionKey(x.source,x.url)||x.id));dirtyProgress=false}
 let h=currentHistory(p.source),imp=currentImport(p.source);
 if(k&&h?.records&&Object.hasOwn(h.records,k))return {status:'solved',reason:'Synced accepted submission',synced:true};
 if(k&&imp?.records&&Object.hasOwn(imp.records,k))return {status:'solved',reason:'Imported solved question',synced:true};
 if(localSolvedKeys.has(k||p.id))return {status:'solved',reason:'Manually marked solved'};
 if(storage.unsolved[k||p.id])return {status:'unsolved',reason:'Manually marked unsolved'};
 if(k&&(h?.complete||imp?.complete))return {status:'unsolved',reason:h?.complete?'Not found in the complete available public history':'Not included in your imported complete solved list'};
 return {status:'unknown',reason:'Submission history not linked or incomplete'};
}
function statusPass(p){
 const f=$('#progress-filter')?.value||'';
 if(!f)return true;let s=progressInfo(p).status;
 return f==='practice'?s==='unknown'||s==='unsolved':s===f;
}
function syncedRows(){
 let list=[];
 for(const s of sources){
  for(const h of [currentHistory(s.id),currentImport(s.id)])if(h?.records)for(const [key,r] of Object.entries(h.records)){
   if(r?.url&&questionKey(s.id,r.url))list.push({id:'history-'+key,source:s.id,title:r.title||key.split(':')[1],url:r.url,difficulty:r.difficulty||'Unrated',tags:r.tags||[],origin:h===currentHistory(s.id)?'Synced history':'Imported history',kind:'problem'});
  }
 }
 return list;
}
function progressCounts(items){const c={solved:0,unsolved:0,unknown:0};for(const p of items)if(p.kind==='problem')c[progressInfo(p).status]++;return c}
function progressBadge(p){const info=progressInfo(p);if(info.status==='resource')return '';let label=({solved:'Solved',unsolved:'Unsolved',unknown:'Unknown'})[info.status];return '<span class="progress-pill '+info.status+'" title="'+esc(info.reason)+'">'+esc(label)+'</span>'}
function setManual(p,mode){
 const key=questionKey(p.source,p.url)||p.id;
 if(progressInfo(p).synced){toast('This solved question is confirmed by your synced or imported history.');return}
 for(const [id,r] of Object.entries(storage.solved))if((questionKey(r.source,r.url)||r.id)===key)delete storage.solved[id];
 delete storage.unsolved[key];
 if(mode==='solved')storage.solved[p.id]=p;
 if(mode==='unsolved')storage.unsolved[key]=true;
 write('solved',storage.solved);write('manual-unsolved',storage.unsolved);dirtyProgress=true;
 toast(mode==='solved'?'Marked solved':mode==='unsolved'?'Marked unsolved':'Manual status cleared');
 render();
}
function parseImported(source,text){
 const records={},urls=text.match(/https?:\/\/[^\s,"'<>]+/g)||[];
 for(let url of urls){
  url=url.replace(/[)\];.]+$/,'');try{let u=new URL(url);const allowed={lc:['leetcode.com','www.leetcode.com'],cc:['codechef.com','www.codechef.com'],hr:['hackerrank.com','www.hackerrank.com'],cf:['codeforces.com','www.codeforces.com'],gfg:['geeksforgeeks.org','www.geeksforgeeks.org'],cs:['cses.fi','www.cses.fi'],dm:['dmoj.ca'],yu:['yukicoder.me'],ex:['exercism.org'],yl:['judge.yosupo.jp'],pe:['projecteuler.net']}[source];if(!allowed?.includes(u.hostname))continue;const k=questionKey(source,url);if(!k)continue;const slug=k.split(':').at(-1);const title=slug.replace(/-/g,' ').replace(/\b\w/g,c=>c.toUpperCase());records[k]={source,title,url:u.href.replace(/^http:/,'https:'),difficulty:'Unrated',tags:[]};}catch{}
 }
 return records;
}
function openImport(id){$('#import-source').value=id||'lc';$('#import-text').value='';$('#import-complete').checked=false;$('#import-modal').showModal()}
function saveImport(e){
 e.preventDefault();const id=$('#import-source').value,text=$('#import-text').value,rec=parseImported(id,text),complete=$('#import-complete').checked;
 if(!Object.keys(rec).length&&!complete){toast('Paste valid official problem links for the selected platform.');return}
 const old=currentImport(id);const records=complete?rec:{...(old?.records||{}),...rec};
 storage.imported[id]={handle:storage.profiles[id]||'',records,complete:complete||!!old?.complete,updatedAt:Date.now()};
 const ok=write('imported-history',storage.imported);dirtyProgress=true;$('#import-modal').close();render();toast(Object.keys(rec).length+' solved links imported'+(ok?'':' (session only)'));
}

const aliases={
 'array':'Arrays','arrays':'Arrays','binary search':'Binary Search','bsearch':'Binary Search','lower bound':'Binary Search','upper bound':'Binary Search','strings':'Strings','string':'Strings','linked lists':'Linked Lists','linked list':'Linked Lists','ll':'Linked Lists','dynamic programming':'Dynamic Programming','dp':'Dynamic Programming','knapsack':'Dynamic Programming','graphs':'Graphs','graph':'Graphs','bfs':'Graphs','dfs':'Graphs','trees':'Trees','tree':'Trees','binary tree':'Trees','bst':'Trees','stack':'Stacks & Queues','stacks':'Stacks & Queues','queue':'Stacks & Queues','queues':'Stacks & Queues','stacks queues':'Stacks & Queues','sorting':'Sorting','sort':'Sorting','greedy':'Greedy','hashing':'Hashing','hash map':'Hashing','hashmap':'Hashing','two pointers':'Two Pointers','two pointer':'Two Pointers','sliding window':'Sliding Window','backtracking':'Backtracking','math':'Math','mathematics':'Math','bit manipulation':'Bit Manipulation','bitmask':'Bit Manipulation','sql':'SQL','database':'SQL','python':'Python','recursion':'Recursion','heap':'Heaps','heaps':'Heaps','priority queue':'Heaps','segment trees':'Segment Trees','segment tree':'Segment Trees','number theory':'Number Theory'
};

Object.assign(aliases,{
 'binary search tree':'Binary Search Tree','binary search trees':'Binary Search Tree','bst':'Binary Search Tree',
 'matrix':'Matrix','matrices':'Matrix','prefix sum':'Prefix Sum','prefix sums':'Prefix Sum','suffix sum':'Prefix Sum',
 'trie':'Trie','tries':'Trie','bfs':'BFS','breadth first search':'BFS','dfs':'DFS','depth first search':'DFS',
 'dijkstra':'Dijkstra','shortest path':'Shortest Path','shortest paths':'Shortest Path',
 'c programming':'C','c':'C','cplusplus':'C++','cpp':'C++','java':'Java','javascript':'JavaScript','js':'JavaScript',
 'oop':'OOP','oops':'OOP','object oriented programming':'OOP','object oriented':'OOP','classes and objects':'Classes and Objects',
 'class':'Classes and Objects','classes':'Classes and Objects','objects':'Classes and Objects','constructors':'Constructors','constructor':'Constructors',
 'loops':'Loops','loop':'Loops','for loop':'Loops','while loop':'Loops','functions':'Functions','function':'Functions',
 'pointers':'Pointers','pointer':'Pointers','conditionals':'Conditionals','if else':'Conditionals','conditional statements':'Conditionals',
 'bitwise':'Bit Manipulation','hash table':'Hashing','hashmap':'Hashing','searching':'Searching','hash map':'Hashing',
 'segment tree':'Segment Trees','stack and queue':'Stacks & Queues','stacks and queues':'Stacks & Queues','stacks queues':'Stacks & Queues',
 'divide and conquer':'Divide and Conquer','union find':'Union Find','disjoint set':'Union Find','dsu':'Union Find'
});
const sortedAliasKeys=Object.keys(aliases).sort((a,b)=>b.length-a.length);
const aliasByTopic={};for(const [key,value] of Object.entries(aliases))(aliasByTopic[value]||=[]).push(key);
const phrase=(hay,needle)=>(' '+hay+' ').includes(' '+needle+' ');
const tagKey=t=>aliases[norm(t)]||({ 'array':'Arrays','hash table':'Hashing','linked list':'Linked Lists','tree':'Trees','graph':'Graphs','heap priority queue':'Heaps','stack':'Stacks & Queues','queue':'Stacks & Queues','depth first search':'DFS','breadth first search':'BFS','bitmask':'Bit Manipulation','sorting':'Sorting','sortings':'Sorting','dp':'Dynamic Programming','strings':'Strings','number theory':'Number Theory','binary search tree':'Binary Search Tree','binary tree':'Trees','hashing':'Hashing','data structures':'Data Structures','shortest paths':'Shortest Path','dfs and similar':'DFS','sortings':'Sorting','bitmasks':'Bit Manipulation','intro':'Introduction'}[norm(t)])||t;
const relatedTags={ 'BFS':['Graphs'], 'DFS':['Graphs'], 'Binary Search Tree':['Trees'], 'Shortest Path':['Graphs'], 'Dijkstra':['Shortest Path','Graphs'], 'Matrix':['Arrays'], 'Prefix Sum':['Arrays'], 'Constructors':['OOP','Classes and Objects'], 'Classes and Objects':['OOP'] };
const normalizeTags=tags=>[...new Set((Array.isArray(tags)?tags:[]).flatMap(t=>{const k=tagKey(t);return [k,...(relatedTags[k]||[])]}))];
const nameToSource={'leetcode':'lc','codechef':'cc','hackerrank':'hr','codeforces':'cf','geeksforgeeks':'gfg','gfg':'gfg','github':'gh','linkedin':'li','cses':'cs','dmoj':'dm','yukicoder':'yu','exercism':'ex','library checker':'yl','project euler':'pe'};

const guides={
 'Arrays':'Start with linear scans, then practice hashing and two-pointer techniques.',
 'Binary Search':'Master sorted-range search first, then boundary search and binary search on the answer.',
 'Strings':'Start with character counting, then practice two pointers, hashing, and sliding windows.',
 'Linked Lists':'Practice traversal and pointer updates before cycle detection and reversal.',
 'Dynamic Programming':'Identify the state, recurrence, and base cases. Start with one-dimensional states.',
 'Graphs':'Begin with BFS and DFS, then move to shortest paths and topological sorting.',
 'Trees':'Start with recursive traversals, then work on binary search trees and path problems.',
 'Stacks & Queues':'Learn push/pop and FIFO operations, then monotonic stacks and queue simulations.',
 'Sorting':'Practice basic sorts, then use sorting to simplify search and greedy problems.',
 'Greedy':'Look for a local choice that can be justified by an exchange argument.',
 'Hashing':'Use key-value lookups for frequencies and fast membership checks.',
 'Two Pointers':'Use the sorted-array or opposing-pointer invariant to reduce repeated work.',
 'Sliding Window':'Maintain the current window state and move its boundaries instead of recomputing.',
 'Backtracking':'Define choices, constraints and a base case; undo each choice before exploring the next.',
 'SQL':'Start with SELECT and filtering before joins, groups, subqueries, and window functions.',
 'Python':'Practice input/output, conditions and loops, then collections and algorithms.'
};
const icons=['[ ]','⌕','Aa','⛓','ƒx','⌘','♧','▤','↕','◆','#','⇄','▣','↶','∑','01','▦','Py','↻','△','▥','÷'];

function parse(q){
 let clean=norm(q),difficulty='',platform='all';
 if(/\b(easy|beginner|basic)\b/.test(clean))difficulty='Easy';
 else if(/\b(hard|advanced|difficult)\b/.test(clean))difficulty='Hard';
 else if(/\b(medium|intermediate|moderate)\b/.test(clean))difficulty='Medium';
 for(const [name,id] of Object.entries(nameToSource)){if(phrase(clean,name)){platform=id;clean=clean.replace(new RegExp('\\b'+name+'\\b','g'),' ')}}
 const text=clean.replace(/\b(easy|beginner|basic|hard|advanced|difficult|medium|intermediate|moderate|show|me|find|give|some|questions?|problems?|practice|coding|on|about|for|from|please|all|the|with|of|topic|in|using|related|to)\b/g,' ').replace(/\s+/g,' ').trim();
 let remaining=' '+text+' ',found=[];
 // Longest phrases first; consume the words so binary search tree is not binary search + tree.
 for(const alias of sortedAliasKeys){
  if(remaining.includes(' '+alias+' ')){const topic=aliases[alias];if(!found.includes(topic))found.push(topic);remaining=remaining.replaceAll(' '+alias+' ',' ')}
 }
 remaining=remaining.trim().replace(/\s+/g,' ');
 return {topic:found[0]||'',topics:found,text,extra:remaining,difficulty,platform};
}
function canonicalUrl(url){try{const u=new URL(url);return u.hostname.replace(/^www\./,'')+u.pathname.replace(/\/$/,'')}catch{return url}}
function allItems(){
 if(renderMemo)return renderMemo;const m=new Map(),byurl=new Map();
 for(const p of [...catalog,...officialSeed.filter(p=>!fullCatalog[p.source]?.rows?.length),...storage.custom,...Object.values(storage.saved),...Object.values(storage.solved),...syncedRows(),...Object.values(fullCatalog).flatMap(x=>x.rows||[]),...Object.values(liveBySource).flat(),...github]){
  if(!p?.id||!safeURL(p.url))continue;
  const key=questionKey(p.source,p.url)||(p.kind==='resource'?p.source+':':'')+canonicalUrl(p.url),old=byurl.get(key);
  const metadata=old&&(/history/i.test(p.origin)||/^Community link/.test(p.origin))?{...p,...old}:p;
  const entry={...metadata,id:old?.id||p.id,providerMatch:p.providerMatch||old?.providerMatch||'',searchText:p.searchText||old?.searchText||'',tags:normalizeTags([...(old?.tags||[]),...(p.tags||[])])};
  byurl.set(key,entry);m.set(entry.id,entry);
 }
 return [...m.values()];
}
const titleTopicCache=new Map(),queryScoreMemo=new Map();
function matchScore(p,parsed){
 if(!parsed.text)return 1;
 let cacheKey=parsed.text+'|'+p.id+'|'+(p.tags||[]).join('|')+'|'+(p.providerMatch||'');if(queryScoreMemo.has(cacheKey))return queryScoreMemo.get(cacheKey);
 const title=norm(p.title),tags=p.tags||[],tagWords=tags.map(norm),combined=title+' '+tagWords.join(' ')+' '+norm(p.searchText||'');
 const provider=norm(p.providerMatch||'')===norm(parsed.text);
 let score=0;
 if(title===parsed.text)score=120;
 else{
  let titleTopics=null;
  const matches=parsed.topics.every(topic=>{
   if(tags.includes(topic))return true;
   if(!titleTopics){const key=p.title+'|'+tagWords.join('|');titleTopics=titleTopicCache.get(key);if(!titleTopics){titleTopics=parse(p.title+' '+tags.join(' ')).topics;titleTopicCache.set(key,titleTopics)}}
   if(titleTopics.includes(topic))return true;
   // Exact topic phrases in provider tags/metadata (e.g. "1D Arrays", "Python Loops").
   const terms=aliasByTopic[topic]||[];
   return terms.some(t=>phrase(combined,t));
  });
  const extra=parsed.extra.split(' ').filter(Boolean);
  const extraOK=extra.every(w=>phrase(combined,w)||phrase(combined,w+'s')||(w.endsWith('s')&&phrase(combined,w.slice(0,-1))));
  if(matches&&extraOK&&(parsed.topics.length||extra.length))score=(parsed.topics.length?60+parsed.topics.length*10:45)+(phrase(title,parsed.text)?30:0)+(extra.length?10:0);
  // A provider's own keyword search can match descriptions not present in public metadata.
  // Keep those results visible with a separate label, ranked below exact topic matches.
  else if(provider)score=32;
 }
 if(queryScoreMemo.size>180000)queryScoreMemo.clear();queryScoreMemo.set(cacheKey,score);return score;
}
function filtered(){let p=parse(query),level=$('#difficulty').value,type=$('#type-filter').value;let result=allItems().map(item=>({item,score:matchScore(item,p)})).filter(({item,score})=>score&&(selected==='all'||item.source===selected)&&(!level||item.difficulty===level)&&(!type||item.kind===type)&&statusPass(item));let order={Easy:0,Medium:1,Hard:2,Unrated:3,Resource:4};let sort=$('#sort').value;result.sort((a,b)=>sort==='name'?a.item.title.localeCompare(b.item.title):sort==='easy'?order[a.item.difficulty]-order[b.item.difficulty]||b.score-a.score:sort==='hard'?(a.item.difficulty==='Resource'?9:2-order[a.item.difficulty])-(b.item.difficulty==='Resource'?9:2-order[b.item.difficulty])||b.score-a.score:b.score-a.score||((a.item.kind==='resource')-(b.item.kind==='resource'))||order[a.item.difficulty]-order[b.item.difficulty]);if(sort==='relevance'&&selected==='all'){const exact=result.filter(x=>x.score===120),other=result.filter(x=>x.score!==120),groups=sources.map(s=>other.filter(x=>x.item.source===s.id));let ordered=[...exact];for(let i=0;groups.some(g=>g.length>i);i++)for(let g of groups)if(g[i])ordered.push(g[i]);return ordered.map(x=>x.item)}return result.map(x=>x.item)}
const difficultyLabel=d=>d==='Hard'?'Difficult':d;
function setDifficulty(value){if(!['','Easy','Medium','Hard','Unrated'].includes(value))return;$('#difficulty').value=value;limit=50;renderExplore();}
function row(p){
 const saved=!!storage.saved[p.id],info=progressInfo(p),solved=info.status==='solved',isProblem=p.kind==='problem';
 const status=isProblem?progressBadge(p):'';
 const action=info.synced?'<span class="sync-check" title="Confirmed by your history">✓</span>':isProblem?'<button class="icon-button '+(solved?'solved':'')+'" data-action="solve" data-id="'+esc(p.id)+'" title="'+(solved?'Mark unsolved':'Mark solved')+'" aria-label="'+(solved?'Mark unsolved':'Mark solved')+'" aria-pressed="'+solved+'">'+(solved?'●':'✓')+'</button>':'';
 return '<div class="problem-row"><div>'+openLink(p.url,esc(p.title),'problem-name')+'<div class="tags">'+status+p.tags.slice(0,3).map(t=>'<span class="tag">'+esc(t)+'</span>').join('')+(p.origin!=='Starter index'?'<span class="tag">'+esc(p.origin)+'</span>':'')+(p.providerMatch&&query&&norm(p.providerMatch)===norm(parse(query).text)?'<span class="tag" title="Returned by the platform keyword search">Provider match</span>':'')+'</div></div><div class="platform-cell" title="'+esc(src(p.source).name)+'">'+mark(p.source)+'<span>'+esc(src(p.source).name)+'</span></div><div class="difficulty '+p.difficulty.toLowerCase()+'">'+esc(difficultyLabel(p.difficulty))+'</div><div class="row-actions"><button class="icon-button '+(saved?'on':'')+'" data-action="save" data-id="'+esc(p.id)+'" aria-label="'+(saved?'Unsave':'Save')+' '+esc(p.title)+'" aria-pressed="'+saved+'" title="'+(saved?'Unsave':'Save')+'">'+(saved?'★':'☆')+'</button>'+action+'</div></div>';
}
function countStats(){const items=allItems();$('#source-count').textContent=sources.length;$('#stat-platforms').textContent=sources.length;$('#source-total-label').textContent=sources.length+' platforms · One workspace';$('#stat-count').textContent=items.filter(p=>p.kind==='problem').length;$('#stat-saved').textContent=Object.keys(storage.saved).length;$('#nav-saved').textContent=Object.keys(storage.saved).length;$('#stat-solved').textContent=progressCounts(items).solved;$('#side-platforms').innerHTML=sources.map(s=>'<button class="side-source" data-source="'+s.id+'">'+mark(s.id)+'<span>'+esc(s.name)+'</span><span class="source-count">'+items.filter(p=>p.source===s.id).length+'</span></button>').join('')}
function renderTopics(){const items=allItems(),p=parse(query);$('#topic-grid').innerHTML=topicList.slice(0,expanded?topicList.length:8).map((t,i)=>'<button class="topic '+(p.topics.includes(t)?'selected':'')+'" data-topic="'+esc(t)+'"><span class="ticon">'+(icons[i]||'·')+'</span><div><b>'+esc(t)+'</b><br><small>'+items.filter(p=>p.tags.includes(t)&&p.kind==='problem').length+' questions</small></div></button>').join('');$('#more-topics').textContent=expanded?'Show less':'All topics'}
function renderFilters(){
 const p=parse(query),counts={},levels={All:0,Easy:0,Medium:0,Hard:0,Unrated:0},level=$('#difficulty').value,type=$('#type-filter').value;for(const item of allItems())if(matchScore(item,p)&&(!type||item.kind===type)&&statusPass(item)){if(!level||item.difficulty===level)counts[item.source]=(counts[item.source]||0)+1;if(selected==='all'||item.source===selected){levels.All++;if(Object.hasOwn(levels,item.difficulty)&&item.difficulty!=='All')levels[item.difficulty]++}}
 for(const [name,count] of Object.entries(levels)){const el=$('#difficulty-count-'+name.toLowerCase());if(el)el.textContent=count.toLocaleString();}
 $$('.difficulty-chip').forEach(btn=>{const active=btn.dataset.difficulty===level;btn.classList.toggle('active',active);btn.setAttribute('aria-pressed',String(active));});
 const label=id=>query?' <small>'+ (counts[id]||0)+'</small>':'';
 $('#source-filters').innerHTML='<button class="filter-chip '+(selected==='all'?'active':'')+'" data-source="all">All platforms</button>'+sources.map(s=>'<button class="filter-chip '+(selected===s.id?'active':'')+'" data-source="'+s.id+'"><span class="mini-dot" style="--source:'+s.color+'"></span>'+esc(s.name)+label(s.id)+'</button>').join('');
}
function sourceSearch(s,q){const terms=q||'data structures algorithms';if(s.id==='gh')return 'https://github.com/search?q='+encodeURIComponent(terms+' coding practice')+'&type=repositories';if(s.id==='li')return 'https://www.linkedin.com/search/results/content/?keywords='+encodeURIComponent(terms+' coding interview');return 'https://www.google.com/search?q='+encodeURIComponent('site:'+s.host+' '+terms+' coding problems')}
function renderSourceSearch(){const topic=parse(query).text||'data structures';$('#source-searches').innerHTML=sources.map(s=>openLink(sourceSearch(s,topic),mark(s.id)+'<span>'+esc(s.name)+'</span><small>Find more ↗</small>','source-search')).join('')}
function renderAssistant(results){let topic=parse(query).topic||parse(query).text||'Arrays';let candidates=(query?results:allItems().filter(p=>p.tags.includes('Arrays'))).filter(p=>p.kind==='problem'&&progressInfo(p).status!=='solved');let order={Easy:0,Medium:1,Hard:2,Unrated:3};candidates.sort((a,b)=>order[a.difficulty]-order[b.difficulty]);let chosen=[],used=new Set();for(let p of candidates){if(!used.has(p.difficulty)&&chosen.length<3){chosen.push(p);used.add(p.difficulty)}}for(let p of candidates){if(chosen.length<3&&!chosen.includes(p))chosen.push(p)}chosen.sort((a,b)=>order[a.difficulty]-order[b.difficulty]);currentPlan=chosen;let msg=guides[topic]||'Practice a foundation problem first, then increase the difficulty. Compare approaches and time complexity as you progress.';$('#assistant-content').innerHTML='<div class="agent-message"><b>'+esc(topic)+'</b><br>'+esc(msg)+'</div><div class="path-label">RECOMMENDED PRACTICE ORDER</div>'+(chosen.length?chosen.map((p,i)=>'<div class="path-item"><span class="path-num">'+(i+1)+'</span><div>'+openLink(p.url,esc(p.title))+'<small>'+esc(src(p.source).name)+' · '+esc(difficultyLabel(p.difficulty))+'</small></div></div>').join(''):'<p class="muted">No unsolved questions match these filters. Try another topic or clear filters.</p>');$('#save-plan').disabled=!chosen.length}
function renderExplore(){renderMemo=null;scoreMemo=new Map();renderMemo=allItems();countStats();renderTopics();renderFilters();renderSourceSearch();const result=filtered(),problems=result.filter(x=>x.kind==='problem').length,res=result.length-problems;$('#results-title').textContent=query?'Results for “'+query+'”':'Problem explorer';const c=progressCounts(result);$('#result-subtitle').textContent=problems+' questions'+(res?' · '+res+' resources':'')+' · '+(selected==='all'?'All platforms':src(selected).name);$('#progress-result-counts').textContent=c.solved+' solved · '+c.unsolved+' unsolved · '+c.unknown+' unknown';$('#results').innerHTML=result.length?result.slice(0,limit).map(row).join(''):'<div class="empty"><b>'+ (Object.values(liveStatus).some(s=>s.kind==='loading')?'Searching live platforms…':'No matching questions yet')+'</b>Try a shorter topic or import more catalog entries. You can add links to your own index.</div>';$('#load-more').classList.toggle('hidden',result.length<=limit);$('#load-more').textContent='Show more ('+Math.max(0,result.length-limit)+' remaining)';$('#search-status').textContent=[cfState,ghState].filter(Boolean).join(' · ');renderAssistant(result);renderLiveStatus();renderMemo=null;scoreMemo=null;renderHourly();}
function renderSaved(){countStats();let list=Object.values(storage.saved);$('#saved-list').innerHTML=list.length?'<div class="table-header"><span>PROBLEM / RESOURCE</span><span>PLATFORM</span><span>LEVEL</span><span>ACTIONS</span></div>'+list.map(row).join(''):'<div class="empty"><b>Your collection is empty</b>Save questions from Explore to revisit them here.</div>'}
function renderProgress(){
 countStats();const items=allItems().filter(p=>p.kind==='problem'),counts=progressCounts(items),
 list=items.filter(p=>progressViewFilter==='practice'?progressInfo(p).status!=='solved':progressViewFilter==='all'||progressInfo(p).status===progressViewFilter);
 $('#progress-body').innerHTML='<div class="progress-grid"><div class="progress-card"><strong class="green-text">'+counts.solved+'</strong><span>Confirmed solved</span></div><div class="progress-card"><strong class="amber-text">'+counts.unsolved+'</strong><span>Known unsolved</span></div><div class="progress-card"><strong>'+counts.unknown+'</strong><span>Status unknown</span></div></div><div class="panel"><div class="section-head"><h3>Progress by platform</h3><button class="button ghost" data-view="profiles">Import history</button></div><p class="muted">Unsolved means not found in a complete available history or marked manually. Unknown means the provider has not confirmed your status.</p>'+sources.filter(s=>!['li','gh'].includes(s.id)).map(s=>{let c=progressCounts(items.filter(p=>p.source===s.id)),h=currentHistory(s.id),imp=currentImport(s.id);return '<div class="progress-platform"><div>'+mark(s.id)+' <b>'+esc(s.name)+'</b></div><span class="green-text">'+c.solved+' solved</span><span class="amber-text">'+c.unsolved+' unsolved</span><span class="muted">'+c.unknown+' unknown</span><small>'+esc(h?.complete||imp?.complete?'Complete available history':h||imp?'Partial history':'Not linked')+'</small></div>'}).join('')+'</div><div class="panel"><div class="section-head"><h3>My questions</h3><select id="progress-view-filter" aria-label="Question progress"><option value="solved">Solved</option><option value="unsolved">Unsolved</option><option value="unknown">Unknown</option><option value="practice">To practice</option><option value="all">All questions</option></select></div><p class="muted">'+list.length+' matching questions</p>'+(list.length?'<div class="problem-table">'+list.slice(0,progressLimit).map(row).join('')+'</div>':'<p class="muted">No matching questions yet. Import your history, or mark a question manually.</p>')+(list.length>progressLimit?'<button class="button ghost load-more" id="progress-more">Show more ('+(list.length-progressLimit)+' remaining)</button>':'')+'</div>';
 $('#progress-view-filter').value=progressViewFilter;$('#progress-view-filter').onchange=e=>{progressViewFilter=e.target.value;progressLimit=40;renderProgress()};if($('#progress-more'))$('#progress-more').onclick=()=>{progressLimit+=40;renderProgress()};
}
function renderProfiles(){
 $('#profile-grid').innerHTML=sources.map(s=>{
 const username=storage.profiles[s.id]||'',imp=currentImport(s.id);
 return '<div class="profile-card"><div class="profile-top">'+mark(s.id)+'<div><h3>'+esc(s.name)+'</h3><p>'+esc(s.desc)+'</p></div></div>'+
 (s.profile?'<form class="profile-form" data-profile="'+s.id+'"><input aria-label="'+esc(s.name)+' username" placeholder="Public username" maxlength="80" value="'+esc(username)+'"><button class="button ghost" type="submit">Save</button></form>':'<div class="profile-state">No public username needed.</div>')+
 '<div class="profile-links">'+(username&&s.profile?openLink(s.profile(username),'Open @'+esc(username)+' (online)')+'<button class="text-button" data-delete-profile="'+s.id+'">Remove</button>':'<span class="profile-state">No saved username</span>')+'</div>'+
 (!['gh','li'].includes(s.id)?'<button class="button ghost full" data-import-source="'+s.id+'">Import solved question links</button><div class="profile-status">'+(imp?Object.keys(imp.records||{}).length+' imported solved links':'No history imported')+'</div>':'')+'</div>';
 }).join('');
}
function showView(v){view=v;['explore','saved','progress','profiles','practice','ai'].forEach(x=>$('#'+x+'-view').classList.toggle('hidden',x!==v));$$('.nav').forEach(b=>b.classList.toggle('active',b.dataset.view===v));$('#page-label').textContent=({explore:'Explore',saved:'Saved problems',progress:'My progress',profiles:'Platform profiles',practice:'Offline practice',ai:'Local AI assistant'})[v];$('.sidebar').classList.remove('open');render();window.scrollTo({top:0,behavior:'instant'})}
function render(){if(view==='explore')renderExplore();if(view==='saved')renderSaved();if(view==='progress')renderProgress();if(view==='profiles')renderProfiles();if(view==='practice')window.renderPractice?.();if(view==='ai')window.renderAI?.()}
function toast(msg){const t=$('#toast');t.textContent=msg;t.classList.add('visible');clearTimeout(toast.timer);toast.timer=setTimeout(()=>t.classList.remove('visible'),2700)}
function saveItem(p){storage.saved[p.id]=p;write('saved',storage.saved)}

function doSearch(q){
 query=q.trim().slice(0,150);$('#search').value=query;const p=parse(query);$('#difficulty').value=p.difficulty;$('#type-filter').value='';selected=p.platform;limit=50;$('#progress-filter').value='';showView('explore');document.querySelector('.results-section').scrollIntoView({behavior:'smooth',block:'start'});
}
let hourlySnapshot=null,hourlyCached=false,hourlyLoading=false,hourlyError=false,hourlyLastCheck=0;
const hourlyLabels={updated:'Updated',community:'Community updated',stale:'Last good snapshot',unavailable:'Unavailable',bundled:'Bundled only'};
function renderLiveStatus(){
 const root=$('#live-status');if(!root)return;const counts={};for(const p of allItems())counts[p.source]=(counts[p.source]||0)+1;
 root.innerHTML=sources.map(s=>{let info=hourlySnapshot?.sources?.[s.id];let fallback=officialSeed.some(p=>p.source===s.id)&&!fullCatalog[s.id]?.rows?.length;let label=hourlyLabels[info?.status]||(fallback?'Initial official catalog':['dm','yu','pe'].includes(s.id)?'Awaiting first catalog update':'Bundled only');if(fallback&&info?.status==='unavailable')label+=' · initial catalog';return '<div class="live-source" title="'+esc(info?.detail||'Starter index')+'">'+mark(s.id)+'<span><b>'+esc(s.name)+'</b><small>'+(counts[s.id]||0)+' entries · '+esc(label)+'</small></span></div>'}).join('');
}
function renderHourly(){
 const stamp=hourlySnapshot?.generatedAt,good=stamp&&!Number.isNaN(Date.parse(stamp));
 const label=hourlyLoading?'Checking public catalog…':good?(hourlyCached||hourlyError?'Cached public catalog':'Hourly public catalog'):'Starter catalog';
 const description=good?'Last server refresh: '+new Date(stamp).toLocaleString()+(hourlyCached||hourlyError?' · Offline or fetch unavailable.':' · GitHub Actions schedules hourly refreshes (direct feeds or labeled community discovery).'):'Public refresh has not completed yet. The bundled catalog and practice lab still work offline.';
 $('#hourly-banner').innerHTML='<div><strong>'+esc(label)+'</strong></div><p>'+esc(description)+'</p>';
}
function applyHourlySnapshot(s,cached=false){
 if(!s||s.version!==1||!s.sources||typeof s.sources!=='object')return false;
 if(hourlySnapshot?.generatedAt&&s.generatedAt&&Date.parse(s.generatedAt)<Date.parse(hourlySnapshot.generatedAt))return false;
 hourlySnapshot=s;hourlyCached=cached;
 for(const src of sources){
  const rows=s.sources[src.id]?.rows;
  if(!Array.isArray(rows))continue;
  fullCatalog[src.id]={rows:rows.filter(r=>r&&r.source===src.id&&typeof r.id==='string'&&typeof r.title==='string'&&safeURL(r.url)&&Array.isArray(r.tags)&&r.tags.every(t=>typeof t==='string')&&['problem','resource'].includes(r.kind)&&['Easy','Medium','Hard','Unrated','Resource'].includes(r.difficulty)).slice(0,40000)};
 }
 renderMemo=null;scoreMemo=null;queryScoreMemo.clear();titleTopicCache.clear();return true;
}
async function refreshHourly(force=false){
 if(hourlyLoading||(!force&&Date.now()-hourlyLastCheck<120000))return;
 hourlyLoading=true;hourlyLastCheck=Date.now();if(view==='explore')renderHourly();
 try{
  const r=await fetch('./catalog-snapshot.json',{cache:'no-store',signal:AbortSignal.timeout(15000)});
  if(!r.ok)throw Error('Feed unavailable');
  const cached=r.headers.get('x-codeatlas-cache')==='offline';
  const data=await r.json();if(!applyHourlySnapshot(data,cached))throw Error('Invalid feed');
  hourlyError=false;
 }catch{hourlyError=true}
 finally{hourlyLoading=false;renderMemo=null;if(view==='explore')renderExplore();}
}
function queueCloudProfile(){}
function loadMoreSource(){}
function syncProfile(){toast('Offline mode: import solved question links instead.')}
function syncAll(){toast('Offline mode: import solved question links per platform.')}
function pauseLive(){document.getElementById('catalog-import').click()}
document.addEventListener('click',e=>{const el=e.target.closest('button,a[data-view]');if(!el)return;if(el.dataset.view){e.preventDefault();showView(el.dataset.view)}if(Object.hasOwn(el.dataset,'difficulty')){setDifficulty(el.dataset.difficulty);return}if(el.dataset.topic){doSearch(el.dataset.topic)}if(el.dataset.moreSource){loadMoreSource(el.dataset.moreSource)}if(el.dataset.syncProfile){syncProfile(el.dataset.syncProfile)}if(el.dataset.importSource){openImport(el.dataset.importSource)}if(el.dataset.source){selected=el.dataset.source;limit=50;if(view!=='explore')showView('explore');else renderExplore()}if(el.dataset.action){const p=allItems().find(x=>x.id===el.dataset.id);if(!p)return;if(el.dataset.action==='save'){if(storage.saved[p.id]){delete storage.saved[p.id];write('saved',storage.saved);toast('Removed from saved')}else{saveItem(p);toast('Saved to your collection')}}if(el.dataset.action==='solve'){setManual(p,progressInfo(p).status==='solved'?'unsolved':'solved');return}render()}if(el.dataset.deleteProfile){delete storage.profiles[el.dataset.deleteProfile];write('profiles',storage.profiles);queueCloudProfile(el.dataset.deleteProfile,null);dirtyProgress=true;renderProfiles()}});
document.addEventListener('submit',e=>{let form=e.target;if(form.dataset.profile){e.preventDefault();let u=form.querySelector('input').value.trim();if(!/^[a-zA-Z0-9_.-]{1,80}$/.test(u)){toast('Enter a public username, not an email or URL.');return}storage.profiles[form.dataset.profile]=u;write('profiles',storage.profiles);queueCloudProfile(form.dataset.profile,u);dirtyProgress=true;renderProfiles();toast('Profile link saved locally.')}});
$('#search-form').onsubmit=e=>{e.preventDefault();doSearch($('#search').value)};$('#browse-all').onclick=()=>doSearch('All questions');$('#close-import').onclick=()=>$('#import-modal').close();$('#import-form').onsubmit=saveImport;$('#import-source').innerHTML=sources.filter(s=>!['gh','li'].includes(s.id)).map(s=>'<option value='+s.id+'>'+esc(s.name)+'</option>').join('');
$('#suggestions').innerHTML=['Binary Search','Dynamic Programming','Linked Lists','Easy arrays'].map(t=>'<button class="suggest" type="button" data-topic="'+esc(t)+'">'+esc(t)+'</button>').join('');
$('#more-topics').onclick=()=>{expanded=!expanded;renderTopics()};
$('#load-more').onclick=()=>{limit+=50;renderExplore()};
$('#clear-filter').onclick=()=>{selected='all';$('#difficulty').value='';$('#type-filter').value='';$('#progress-filter').value='';$('#sort').value='relevance';limit=50;renderExplore()};
['#difficulty','#type-filter','#sort','#progress-filter'].forEach(sel=>$(sel).onchange=()=>{limit=50;renderExplore()});
$('#refresh-cf').onclick=pauseLive;$('#save-plan').onclick=()=>{currentPlan.forEach(saveItem);renderExplore();toast('Recommended questions saved')};$('#mobile-menu').onclick=()=>$('.sidebar').classList.toggle('open');
$('#res-platform').innerHTML=sources.map(s=>'<option value="'+s.id+'">'+esc(s.name)+'</option>').join('');
$('#add-btn').onclick=()=>$('#modal').showModal();$('#close-modal').onclick=()=>$('#modal').close();
$('#resource-form').onsubmit=e=>{e.preventDefault();let url=safeURL($('#res-url').value),title=$('#res-title').value.trim(),source=$('#res-platform').value,difficulty=$('#res-difficulty').value;if(!url||!title){toast('Enter a title and a valid HTTPS link.');return}storage.custom.push({id:'custom-'+crypto.randomUUID(),source,title,url,difficulty,tags:$('#res-tags').value.split(',').map(t=>t.trim()).filter(Boolean).slice(0,8),kind:difficulty==='Resource'?'resource':'problem',origin:'Personal index'});write('custom',storage.custom);$('#modal').close();e.target.reset();showView('explore');toast('Added to your personal index')};
showView('explore');
document.getElementById('catalog-import').addEventListener('change',async e=>{
 try {
 const file=e.target.files[0]; if(!file)return; if(file.size>10*1024*1024)throw Error('Choose a JSON file under 10 MB.');
 const data=JSON.parse(await file.text()),entries=Array.isArray(data)?data:data.rows;
 if(!Array.isArray(entries))throw Error('Expected a JSON array or an object containing rows.');
 const rows=entries.filter(r=>r&&sources.some(s=>s.id===r.source)&&typeof r.title==='string'&&safeURL(r.url)).map(r=>({id:'import-'+crypto.randomUUID(),source:r.source,title:r.title.slice(0,200),url:safeURL(r.url),difficulty:['Easy','Medium','Hard','Unrated','Resource'].includes(r.difficulty)?r.difficulty:'Unrated',tags:Array.isArray(r.tags)?r.tags.filter(x=>typeof x==='string').slice(0,20):[],kind:r.kind==='resource'||r.difficulty==='Resource'?'resource':'problem',origin:'Imported catalog'}));
 if(!rows.length)throw Error('No valid catalog entries.');
 const map=new Map(storage.custom.map(r=>[r.source+'|'+canonicalUrl(r.url),r]));rows.forEach(r=>map.set(r.source+'|'+canonicalUrl(r.url),r));const updated=[...map.values()];
 if(!write('custom',updated))throw Error('Not enough browser storage for this import.');
 storage.custom=updated;renderMemo=null;render();toast(rows.length+' catalog entries imported');
 }catch(err){toast(err.message||'Import failed')}finally{e.target.value=''}
});
document.getElementById('backup').onclick=()=>{
 const keys=Object.keys(localStorage).filter(k=>k.startsWith('ca-'));const values=Object.fromEntries(keys.map(k=>[k,localStorage.getItem(k)]));
 const url=URL.createObjectURL(new Blob([JSON.stringify({format:'CodeAtlas-offline-1',values},null,2)],{type:'application/json'}));const a=document.createElement('a');a.href=url;a.download='CodeAtlas-backup.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);toast('Backup exported');
};
document.getElementById('restore').onchange=async e=>{
 try{const f=e.target.files[0];if(!f)return;if(f.size>15*1024*1024)throw Error('Backup too large.');const b=JSON.parse(await f.text());if(b.format!=='CodeAtlas-offline-1'||!b.values||typeof b.values!=='object')throw Error('Invalid backup format.');
 const allowed=['ca-saved','ca-solved','ca-profiles','ca-custom','ca-profile-history','ca-imported-history','ca-manual-unsolved','ca-local-practice','ca-ai-chat','ca-ai-model'];
 if(!confirm('Restore saved CodeAtlas data from this backup? Matching local values will be replaced.'))return;
 for(const k of allowed){if(typeof b.values[k]==='string'){JSON.parse(b.values[k]);localStorage.setItem(k,b.values[k]);}}
 location.reload();
 }catch(err){toast(err.message||'Restore failed')}finally{e.target.value=''}
};

// Installable app shell: never cache private catalog, profile or authentication responses.
(function initInstallApp(){
 const button=document.getElementById('install-app'),help=document.getElementById('install-help');
 if(!button||!help)return;
 let deferred=null;
 const isInstalled=()=>window.matchMedia('(display-mode: standalone)').matches||navigator.standalone===true;
 function setVisibility(){button.hidden=isInstalled();}
 setVisibility();
 window.matchMedia('(display-mode: standalone)').addEventListener?.('change',setVisibility);
 window.addEventListener('beforeinstallprompt',e=>{e.preventDefault();deferred=e;button.hidden=false;});
 window.addEventListener('appinstalled',()=>{deferred=null;button.hidden=true;help.close();toast('CodeAtlas installed');});
 button.addEventListener('click',async()=>{
  if(deferred){
   const prompt=deferred;deferred=null;
   try{await prompt.prompt();const result=await prompt.userChoice;if(result?.outcome==='accepted'){toast('Installing CodeAtlas');return;}}catch{}
  }
  help.showModal();
 });
 document.getElementById('close-install').onclick=()=>help.close();
 document.getElementById('install-help-done').onclick=()=>help.close();
 document.getElementById('install-copy-url').onclick=async()=>{const url='https://gokulb16.github.io/codeatlas-pwa/';try{await navigator.clipboard.writeText(url);toast('Live app link copied')}catch{window.prompt('Copy this link and open in Edge or Chrome',url)}};
 if('serviceWorker' in navigator&&window.isSecureContext){
  const sw=navigator.serviceWorker;let hadController=!!sw.controller,registration=null,lastUpdate=0;
  // Do not reload while somebody is editing a practice response; tell them a new version is ready.
  sw.addEventListener('controllerchange',()=>{if(hadController)toast('CodeAtlas updated. Reopen or refresh to use the new version.');hadController=true;});
  const checkUpdate=()=>{if(registration&&Date.now()-lastUpdate>60000){lastUpdate=Date.now();registration.update().catch(()=>{});}};
  const register=async()=>{try{registration=await sw.register('./sw.js',{scope:'./',updateViaCache:'none'});checkUpdate();await sw.ready;$('#offline-ready').textContent='Offline app ready';}
    catch{$('#offline-ready').textContent='Offline cache unavailable';}};
  if(document.readyState==='complete')register();else window.addEventListener('load',register,{once:true});
  window.addEventListener('focus',checkUpdate);window.addEventListener('online',checkUpdate);
 }
})();
if(typeof fetch==='function'){window.addEventListener('load',()=>refreshHourly(true));window.addEventListener('focus',()=>refreshHourly());window.addEventListener('online',()=>refreshHourly(true));if(typeof setInterval==='function')setInterval(()=>{if(!document.hidden)refreshHourly()},300000);}
