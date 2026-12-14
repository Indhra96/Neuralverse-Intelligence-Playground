from __future__ import annotations
import base64, json, math, os, re, sqlite3, time, uuid
from contextlib import contextmanager
from pathlib import Path
from typing import Any
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from openai import OpenAI
from dotenv import load_dotenv
from pydantic import BaseModel, Field
from pypdf import PdfReader
from docx import Document

APP_DIR = Path(__file__).resolve().parent
load_dotenv(APP_DIR / '.env')
DB_PATH = Path(os.getenv('DATABASE_PATH', str(APP_DIR / 'neuralverse.sqlite3')))
DB_PATH.parent.mkdir(parents=True, exist_ok=True)
MODEL = os.getenv('OPENAI_MODEL', 'gpt-4.1-mini')
VISION_MODEL = os.getenv('OPENAI_VISION_MODEL', MODEL)
EMBED_MODEL = os.getenv('OPENAI_EMBEDDING_MODEL', 'text-embedding-3-small')
app = FastAPI(title='NEURALVERSE API', version='1.0.0')
origins = [x.strip() for x in os.getenv('CORS_ORIGINS', 'http://localhost:8000,http://127.0.0.1:8000').split(',') if x.strip()]
app.add_middleware(CORSMiddleware, allow_origins=origins, allow_credentials=False, allow_methods=['GET','POST','DELETE'], allow_headers=['*'])

@contextmanager
def db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally: conn.close()

with db() as conn:
    conn.executescript('''CREATE TABLE IF NOT EXISTS experiments(id TEXT PRIMARY KEY, kind TEXT NOT NULL, title TEXT NOT NULL, payload TEXT NOT NULL, created_at TEXT DEFAULT CURRENT_TIMESTAMP); CREATE TABLE IF NOT EXISTS chunks(id TEXT PRIMARY KEY, document_id TEXT NOT NULL, filename TEXT NOT NULL, chunk_index INTEGER NOT NULL, content TEXT NOT NULL, embedding TEXT NOT NULL, created_at TEXT DEFAULT CURRENT_TIMESTAMP);''')

def client() -> OpenAI:
    key = os.getenv('OPENAI_API_KEY')
    if not key: raise HTTPException(503, 'AI provider is not configured. Set OPENAI_API_KEY in the backend environment.')
    return OpenAI(api_key=key)

class PromptRequest(BaseModel):
    prompt: str = Field(min_length=1, max_length=30000)
    system: str = Field(default='You are a helpful assistant.', max_length=5000)
    temperature: float = Field(default=0.7, ge=0, le=2)
    max_tokens: int = Field(default=1024, ge=1, le=8192)
    json_mode: bool = False
    compare: bool = False

class VisionRequest(BaseModel):
    image_data_url: str
    question: str = 'Describe this image. Identify notable objects, scene context, and any visible text.'

class AgentRequest(BaseModel):
    task: str = Field(min_length=5, max_length=6000)

class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=6000)

def completion(messages, *, model=None, temperature=0.7, max_tokens=1024, json_mode=False):
    args: dict[str, Any] = {'model': model or MODEL, 'messages': messages, 'temperature': temperature, 'max_tokens': max_tokens}
    if json_mode: args['response_format'] = {'type':'json_object'}
    return client().chat.completions.create(**args)

@app.get('/api/health')
def health():
    return {'ok':True, 'provider_configured':bool(os.getenv('OPENAI_API_KEY')), 'model':MODEL if os.getenv('OPENAI_API_KEY') else None, 'vision_model':VISION_MODEL if os.getenv('OPENAI_API_KEY') else None, 'web_search':'OpenAI Responses web_search tool' if os.getenv('OPENAI_API_KEY') else None}

@app.post('/api/prompt')
def prompt(req: PromptRequest):
    started=time.perf_counter()
    msgs=[{'role':'system','content':req.system},{'role':'user','content':req.prompt}]
    result=completion(msgs, temperature=req.temperature, max_tokens=req.max_tokens, json_mode=req.json_mode)
    answer=result.choices[0].message.content or ''
    data={'answer':answer,'model':result.model,'input_tokens':result.usage.prompt_tokens if result.usage else None,'output_tokens':result.usage.completion_tokens if result.usage else None,'latency_ms':round((time.perf_counter()-started)*1000)}
    if req.compare:
        other=completion(msgs, temperature=min(2,req.temperature+0.35), max_tokens=req.max_tokens, json_mode=req.json_mode)
        data['comparison']={'answer':other.choices[0].message.content or '', 'model':other.model, 'temperature':min(2,req.temperature+0.35)}
    return data

@app.post('/api/prompt/stream')
def prompt_stream(req: PromptRequest):
    def events():
        try:
            stream_args={'model':MODEL,'messages':[{'role':'system','content':req.system},{'role':'user','content':req.prompt}],'temperature':req.temperature,'max_tokens':req.max_tokens,'stream':True,'stream_options':{'include_usage':True}}
            if req.json_mode: stream_args['response_format']={'type':'json_object'}
            stream=client().chat.completions.create(**stream_args)
            for chunk in stream:
                text=chunk.choices[0].delta.content
                if text: yield 'data: '+json.dumps({'text':text})+'\n\n'
                if chunk.usage: yield 'data: '+json.dumps({'usage':{'input_tokens':chunk.usage.prompt_tokens,'output_tokens':chunk.usage.completion_tokens}})+'\n\n'
            yield 'data: '+json.dumps({'done':True,'model':MODEL})+'\n\n'
        except Exception as exc: yield 'data: '+json.dumps({'error':str(exc)})+'\n\n'
    return StreamingResponse(events(),media_type='text/event-stream',headers={'Cache-Control':'no-cache','X-Accel-Buffering':'no'})

@app.post('/api/prompt/evolve')
def evolve(req: PromptRequest):
    result=completion([{'role':'system','content':'Improve the user prompt. Return JSON with keys: diagnosis (string), stages (array of objects with name and prompt), final_prompt (string). Make no unsupported promises.'},{'role':'user','content':req.prompt}],temperature=0.4,max_tokens=1800,json_mode=True)
    try: return json.loads(result.choices[0].message.content or '{}')
    except json.JSONDecodeError: return {'final_prompt':result.choices[0].message.content or ''}

@app.post('/api/vision')
def vision(req: VisionRequest):
    if not req.image_data_url.startswith('data:image/'): raise HTTPException(400,'Expected an image data URL.')
    try:
        result=client().chat.completions.create(model=VISION_MODEL,temperature=0.2,max_tokens=1000,messages=[{'role':'user','content':[{'type':'text','text':req.question+' Include visible text when possible. Distinguish observation from uncertainty.'},{'type':'image_url','image_url':{'url':req.image_data_url}}]}])
        return {'answer':result.choices[0].message.content or '', 'model':result.model, 'input_tokens':result.usage.prompt_tokens if result.usage else None, 'output_tokens':result.usage.completion_tokens if result.usage else None}
    except Exception as exc: raise HTTPException(502, f'Vision request failed: {exc}')

@app.post('/api/canvas/predict')
def predict(req: VisionRequest):
    if not req.image_data_url.startswith('data:image/'): raise HTTPException(400,'Expected an image data URL.')
    prompt='Classify the main drawn or pictured subject. Return JSON with keys: label (string), alternatives (array of up to five objects each with label and estimated_confidence from 0 to 1), and visual_features (string). Estimated confidence is a vision language model estimate, not a calibrated classifier probability.'
    try:
        result=client().chat.completions.create(model=VISION_MODEL,temperature=0.1,max_tokens=700,response_format={'type':'json_object'},messages=[{'role':'system','content':'You are an image classification assistant. Return valid JSON only and do not claim calibrated confidence.'},{'role':'user','content':[{'type':'text','text':prompt},{'type':'image_url','image_url':{'url':req.image_data_url}}]}])
        raw=result.choices[0].message.content or '{}'
        try: prediction=json.loads(raw)
        except json.JSONDecodeError: prediction={'label':raw,'alternatives':[],'visual_features':''}
        prediction['alternatives']=(prediction.get('alternatives') or [])[:5]
        return {'prediction':prediction,'model':result.model,'input_tokens':result.usage.prompt_tokens if result.usage else None,'output_tokens':result.usage.completion_tokens if result.usage else None,'confidence_note':'Estimated by a vision language model; not calibrated classifier confidence.'}
    except Exception as exc: raise HTTPException(502,f'Canvas classification failed: {exc}')

@app.post('/api/documents')
async def add_documents(files: list[UploadFile] = File(...)):
    c=client(); added=[]
    for file in files:
        name=Path(file.filename or 'upload').name
        raw=await file.read()
        if len(raw)>20*1024*1024: raise HTTPException(413,f'{name} exceeds 20 MB.')
        suffix=Path(name).suffix.lower()
        try:
            if suffix=='.pdf': text='\n'.join(page.extract_text() or '' for page in PdfReader(__import__('io').BytesIO(raw)).pages)
            elif suffix=='.docx': text='\n'.join(p.text for p in Document(__import__('io').BytesIO(raw)).paragraphs)
            elif suffix in ('.txt','.md'): text=raw.decode('utf-8-sig')
            else: raise HTTPException(415,f'Unsupported file type: {suffix}')
        except HTTPException: raise
        except Exception as exc: raise HTTPException(400,f'Could not parse {name}: {exc}')
        text=re.sub(r'\s+',' ',text).strip()
        if not text: raise HTTPException(400,f'No extractable text found in {name}.')
        chunks=[text[i:i+1000] for i in range(0,len(text),850)]
        docid=str(uuid.uuid4())
        for start in range(0,len(chunks),64):
            batch=chunks[start:start+64]
            embeddings=c.embeddings.create(model=EMBED_MODEL,input=batch).data
            with db() as conn:
                for j,(chunk,emb) in enumerate(zip(batch,embeddings)):
                    conn.execute('INSERT INTO chunks VALUES(?,?,?,?,?,?,CURRENT_TIMESTAMP)',(str(uuid.uuid4()),docid,name,start+j,chunk,json.dumps(emb.embedding)))
        added.append({'filename':name,'chunks':len(chunks),'characters':len(text),'document_id':docid})
        del docid
    return {'documents':added}

@app.get('/api/documents')
def list_documents():
    with db() as conn:
        rows=conn.execute('SELECT document_id,filename,COUNT(*) chunks,MAX(created_at) created_at FROM chunks GROUP BY document_id,filename ORDER BY created_at DESC').fetchall()
    return {'documents':[dict(r) for r in rows]}

@app.delete('/api/documents/{document_id}')
def delete_document(document_id:str):
    with db() as conn: cur=conn.execute('DELETE FROM chunks WHERE document_id=?',(document_id,))
    return {'deleted_chunks':cur.rowcount}

def cosine(a,b):
    dot=sum(x*y for x,y in zip(a,b)); na=math.sqrt(sum(x*x for x in a)); nb=math.sqrt(sum(y*y for y in b))
    return dot/(na*nb) if na and nb else 0

@app.post('/api/knowledge/ask')
def knowledge_ask(req: AskRequest):
    c=client()
    with db() as conn: rows=conn.execute('SELECT id,filename,chunk_index,content,embedding FROM chunks').fetchall()
    if not rows: raise HTTPException(400,'Upload and index at least one document first.')
    q=c.embeddings.create(model=EMBED_MODEL,input=req.question).data[0].embedding
    scored=sorted(((cosine(q,json.loads(r['embedding'])),r) for r in rows),key=lambda x:x[0],reverse=True)[:5]
    context='\n\n'.join(f"[S{i+1}] {r['filename']} (chunk {r['chunk_index']+1}): {r['content']}" for i,(_,r) in enumerate(scored))
    result=completion([{'role':'system','content':'Answer using only the supplied source excerpts. Cite claims using [S1] style references. If the sources do not contain the answer, say so.'},{'role':'user','content':f'Question: {req.question}\n\nSource excerpts:\n{context}'}],temperature=0.2,max_tokens=1200)
    return {'answer':result.choices[0].message.content or '', 'model':result.model, 'sources':[{'citation':f'S{i+1}','filename':r['filename'],'chunk':r['chunk_index']+1,'similarity':round(score,4),'text':r['content']} for i,(score,r) in enumerate(scored)]}

@app.post('/api/agents/run')
def agent_run(req: AgentRequest):
    started=time.perf_counter()
    try:
        research=client().responses.create(model=MODEL,tools=[{'type':'web_search'}],tool_choice='required',input=[{'role':'system','content':'You are the research agent. Use web search to find recent, relevant evidence. Return concise findings with source URLs and separate verified facts from uncertainty. Do not invent search results.'},{'role':'user','content':req.task}])
        research_text=getattr(research,'output_text','')
        tool_events=[]
        for item in getattr(research,'output',[]) or []:
            if getattr(item,'type','') in ('web_search_call','web_search'):
                action=getattr(item,'action',None)
                sources=getattr(action,'sources',[]) if action else []
                tool_events.append({'type':'web_search','status':getattr(item,'status','completed'),'sources':[{'title':getattr(src,'title','Source'),'url':getattr(src,'url','')} for src in sources]})
        analysis=completion([{'role':'system','content':'You are the analysis agent. Analyze the research notes, group the key findings, identify gaps, and preserve source URLs. Do not add unsupported facts.'},{'role':'user','content':f'Task: {req.task}\n\nResearch output:\n{research_text}'}],temperature=0.2,max_tokens=1200)
        analysis_text=analysis.choices[0].message.content or ''
        writing=completion([{'role':'system','content':'You are the writing agent. Write a concise, useful final response based only on the research and analysis below. Retain source URLs and do not claim unperformed tool use.'},{'role':'user','content':f'Task: {req.task}\n\nResearch:\n{research_text}\n\nAnalysis:\n{analysis_text}'}],temperature=0.3,max_tokens=1400)
        final=writing.choices[0].message.content or ''
        return {'status':'completed','result':final,'intermediate_results':[{'agent':'Research','text':research_text},{'agent':'Analysis','text':analysis_text}],'tool_events':tool_events,'duration_ms':round((time.perf_counter()-started)*1000),'model':MODEL,'stages':[{'name':'Research','status':'completed' if tool_events else 'completed_no_search_reported'},{'name':'Analysis','status':'completed'},{'name':'Writing','status':'completed'}]}
    except Exception as exc: raise HTTPException(502,f'Agent workflow failed: {exc}')

class SaveRequest(BaseModel):
    kind:str=Field(min_length=1,max_length=40); title:str=Field(min_length=1,max_length=200); payload:dict
@app.post('/api/experiments')
def save_experiment(req:SaveRequest):
    eid=str(uuid.uuid4())
    with db() as conn: conn.execute('INSERT INTO experiments(id,kind,title,payload) VALUES(?,?,?,?)',(eid,req.kind,req.title,json.dumps(req.payload)))
    return {'id':eid,'saved':True}
@app.get('/api/experiments')
def get_experiments():
    with db() as conn: rows=conn.execute('SELECT * FROM experiments ORDER BY created_at DESC').fetchall()
    return {'experiments':[{'id':r['id'],'kind':r['kind'],'title':r['title'],'payload':json.loads(r['payload']),'created_at':r['created_at']} for r in rows]}

from fastapi.staticfiles import StaticFiles
app.mount('/', StaticFiles(directory=APP_DIR.parent / 'frontend', html=True), name='frontend')
