/* Offline browser demo adapters; intentionally no model or web calls. */
(()=>{
const K='neuralverse.offline.v1', net=window.fetch.bind(window);
const read=()=>{try{return JSON.parse(localStorage.getItem(K)||'{"documents":[],"experiments":[]}')}catch(e){return{documents:[],experiments:[]}}};
const save=d=>localStorage.setItem(K,JSON.stringify(d));
const reply=(x,status=200)=>new Response(JSON.stringify(x),{status,headers:{'Content-Type':'application/json'}});
const data=async o=>{try{return JSON.parse(o.body||'{}')}catch(e){return{}}};
const answer=(p,s)=>'Offline demo response (rule-based; no AI model is connected)\n\nI understood your request as: “'+p+'”\n\nFor a more useful result, specify the audience, constraints, and desired format. '+(String(p).trim().split(/\s+/).length<12?'Add context or an example.':'Your prompt has detail; state how success should be judged.')+(s?'\n\nInstruction: '+s.slice(0,140):'');
window.fetch=async(input,opts={})=>{
 const u=typeof input==='string'?input:input.url,p=new URL(u,location.href).pathname;
 if(!p.startsWith('/api/'))return net(input,opts);
 const d=read(),b=await data(opts),m=(opts.method||'GET').toUpperCase();
 if(p==='/api/health')return reply({ok:true,provider_configured:false,demo_mode:true});
 if(p==='/api/prompt/stream'){const a=answer(b.prompt||'',b.system||''),ev=a.match(/.{1,48}/gs)||[];return new Response(ev.map(x=>'data: '+JSON.stringify({text:x})+'\n\n').join('')+'data: '+JSON.stringify({done:true,model:'Offline demo'})+'\n\n',{headers:{'Content-Type':'text/event-stream'}})}
 if(p==='/api/prompt/evolve')return reply({diagnosis:'Offline mode provides a reusable prompt template; no model is called.',stages:[{name:'Clarify goal',prompt:'State the outcome and audience.\n\n'+(b.prompt||'')},{name:'Add constraints',prompt:'Specify tone, length, required facts, and exclusions.'}],final_prompt:'Goal: '+(b.prompt||'')+'\nAudience: [who]
Constraints: [length, tone, sources]
Format: [steps, list, table, prose]
Ask when key information is missing.'});
 if(p==='/api/experiments'&&m==='GET')return reply({experiments:d.experiments});
 if(p==='/api/experiments'&&m==='POST'){d.experiments.unshift({id:crypto.randomUUID(),kind:b.kind,title:b.title,payload:b.payload,created_at:new Date().toLocaleString()});save(d);return reply({saved:true})}
 if(p==='/api/documents'&&m==='GET')return reply({documents:d.documents.map(x=>({filename:x.filename,chunks:x.parts.length,document_id:x.id}))});
 if(p==='/api/documents'&&m==='POST'){const fs=opts.body?.getAll?.('files')||[],added=[];for(const f of fs){if(!/\.(txt|md)$/i.test(f.name))return reply({detail:f.name+': offline indexing supports TXT/Markdown only; PDF/DOCX extraction needs a backend.'},400);const t=await f.text(),parts=[];for(let i=0;i<t.length;i+=900)parts.push(t.slice(i,i+900));const x={id:crypto.randomUUID(),filename:f.name,parts};d.documents.unshift(x);added.push({filename:x.filename,chunks:parts.length})}save(d);return reply({documents:added})}
 if(p==='/api/knowledge/ask'){const words=(b.question||'').toLowerCase().split(/\W+/).filter(x=>x.length>2),hits=[];d.documents.forEach(doc=>doc.parts.forEach((text,i)=>{const score=words.filter(w=>text.toLowerCase().includes(w)).length;if(score)hits.push({doc,text,i,score})}));hits.sort((x,y)=>y.score-x.score);const top=hits.slice(0,4);if(!top.length)return reply({detail:d.documents.length?'No matching passages; try different words.':'Add TXT or Markdown documents first.'},400);return reply({answer:'Offline keyword search found '+top.length+' passage(s). No AI or embeddings were used.\n\n'+top.map((x,i)=>'[S'+(i+1)+'] '+x.text.slice(0,350)).join('\n\n'),sources:top.map((x,i)=>({citation:'S'+(i+1),filename:x.doc.filename,chunk:x.i+1,similarity:x.score/Math.max(1,words.length),text:x.text}))})}
 if(p==='/api/vision')return reply({answer:'Offline image demo: the file stays in this browser. No vision model is connected, so image contents cannot be identified. Question: “'+(b.question||'Describe this image')+'”',model:'Offline demo'});
 if(p==='/api/canvas/predict')return reply({prediction:{label:'Drawing received',alternatives:[{label:'Shape or sketch',estimated_confidence:.5}],visual_features:'Demo only; no classifier ran.'},confidence_note:'Illustrative only, not a model prediction.',model:'Offline demo'});
 if(p==='/api/agents/run')return reply({status:'simulated',result:'Offline task plan for: “'+(b.task||'')+'”\n\nResearch: web search is unavailable.\nAnalysis: list questions, evidence, and assumptions to check.\nWriting: draft a summary after gathering sources.\n\nNo web search or external agent was run.',tool_events:[],duration_ms:0,model:'Offline demo',stages:[{name:'Research',status:'simulated · no web access'},{name:'Analysis',status:'task breakdown'},{name:'Writing',status:'draft plan'}]});
 return reply({detail:'Not available offline.'},404)
};
const badge=()=>{const x=document.querySelector('.connection');if(x){x.querySelector('.dot').style.background='#51d6e4';x.querySelector('b').textContent='Offline demo ready';x.querySelector('small').textContent='In-browser mode · no AI model'}const l=document.querySelector('.live');if(l)l.innerHTML='<i></i> OFFLINE DEMO'};
if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',badge,{once:true});else badge();
})();
