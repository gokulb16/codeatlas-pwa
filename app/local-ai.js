'use strict';
(() => {
let history=read('ai-chat',[]);if(!Array.isArray(history))history=[];
history=history.filter(m=>m&&['assistant','user'].includes(m.role)&&typeof m.content==='string').slice(-30);
let addr='', controller=null;const direct='http://127.0.0.1:11434/api';
const status=msg=>$('#model-status').textContent=msg;
function update(){const root=$('#local-chat');root.replaceChildren();for(const msg of history){const article=document.createElement('article');article.className='chat-message '+msg.role;const h=document.createElement('h3');h.textContent=msg.role==='user'?'You':'Local model';const body=document.createElement('pre');body.textContent=msg.content;article.append(h,body);if(msg.role==='assistant'){const b=document.createElement('button');b.className='button ghost';b.textContent='Copy answer';b.onclick=async()=>{try{await navigator.clipboard.writeText(msg.content);toast('Copied')}catch{toast('Select and copy the answer manually')}};article.append(b)}root.append(article)}if(!history.length){let p=document.createElement('p');p.className='muted';p.textContent='Start with a coding question, pasted code or an offline practice exercise.';root.append(p)}root.scrollTop=root.scrollHeight}
function save(){write('ai-chat',history.slice(-30))}
async function detect(){
 if(controller)return;$('#detect-models').disabled=true;status('Checking local Ollama…');
 try{
 let data=null;for(const candidate of (['localhost','127.0.0.1'].includes(location.hostname)?['/api/ollama',direct]:[direct])){try{const r=await fetch(candidate+'/tags',{signal:AbortSignal.timeout(4000),cache:'no-store'});if(!r.ok)continue;const d=await r.json();if(Array.isArray(d.models)){data=d;addr=candidate;break}}catch{}}
 if(!data)throw Error('Ollama is not reachable. Start Ollama, then Detect models. If the browser blocks local requests, run the CodeAtlas launcher.');
 const models=data.models.map(m=>m.name||m.model).filter(n=>typeof n==='string');const select=$('#local-model');select.replaceChildren();
 for(const n of models){let opt=document.createElement('option');opt.value=n;opt.textContent=n;select.append(opt)}
 if(!models.length){let opt=new Option('No model installed','');select.append(opt);status('Ollama is running, but no model is installed. Download a model once while online, then use it offline.');return}
 const pref=read('ai-model','');select.value=models.includes(pref)?pref:models.find(n=>/coder|qwen/i.test(n))||models[0];write('ai-model',select.value);status('Connected to Ollama locally · '+models.length+' installed model'+(models.length===1?'':'s'));
 }catch(e){addr='';status(e.message);$('#local-model').replaceChildren(new Option('No model detected',''))}
 finally{$('#detect-models').disabled=false}
}
$('#local-model').onchange=e=>write('ai-model',e.target.value);
$('#detect-models').onclick=detect;
$('#clear-ai').onclick=()=>{if(controller)return;if(confirm('Clear the saved local AI conversation?')){history=[];save();update()}};
$('#stop-ai').onclick=()=>controller?.abort();
$('#local-ai-form').onsubmit=async e=>{
 e.preventDefault();if(controller)return;const prompt=$('#ai-input').value.trim();if(!prompt)return;
 const model=$('#local-model').value;if(!model||!addr){toast('Detect and select an installed local model first.');return}
 history.push({role:'user',content:prompt});history=history.slice(-30);const messages=[{role:'system',content:'You are CodeAtlas, a local coding tutor. Explain solutions clearly and give complexity where relevant. Never claim to have executed code. For a hint request, avoid revealing the full solution.'},...history.slice(-12)];
 const reply={role:'assistant',content:''};history.push(reply);$('#ai-input').value='';save();update();
 controller=new AbortController();$('#send-ai').disabled=true;$('#stop-ai').classList.remove('hidden');status('Generating on your device…');
 try{
 const res=await fetch(addr+'/chat',{method:'POST',cache:'no-store',headers:{'Content-Type':'application/json'},signal:controller.signal,body:JSON.stringify({model,messages,stream:true})});
 if(!res.ok)throw Error('Local model request failed (HTTP '+res.status+').');
 if(!res.body)throw Error('Streaming unavailable.');
 const reader=res.body.getReader(),decoder=new TextDecoder();let buffer='';
 function consume(line){if(!line.trim())return;let item=JSON.parse(line);if(item.error)throw Error(item.error);if(typeof item.message?.content==='string')reply.content+=item.message.content;}
 while(true){const {value,done}=await reader.read();if(done)break;buffer+=decoder.decode(value,{stream:true});const lines=buffer.split('\n');buffer=lines.pop();lines.forEach(consume);update()}
 buffer+=decoder.decode();consume(buffer);if(!reply.content)reply.content='The model returned no text. Try another installed model.';
 status('Local response complete.');
 }catch(err){if(!reply.content)reply.content=err.name==='AbortError'?'Generation stopped.':('Could not generate: '+err.message);status(err.name==='AbortError'?'Generation stopped.':'Local request failed. Check that Ollama is running.')}
 finally{controller=null;$('#send-ai').disabled=false;$('#stop-ai').classList.add('hidden');save();update()}
};
window.renderAI=()=>update();
})();
