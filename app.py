from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel
from pathlib import Path
import sqlite3, json, hashlib, random, statistics
from datetime import datetime, timezone
from sklearn.ensemble import IsolationForest

ROOT=Path(__file__).parent
app=FastAPI(title='ProcureGuard',version='0.1.0')
def db():
 c=sqlite3.connect(ROOT/'audit.db'); c.row_factory=sqlite3.Row
 c.execute('CREATE TABLE IF NOT EXISTS events (id INTEGER PRIMARY KEY, time TEXT, case_id TEXT, action TEXT, note TEXT, previous TEXT, hash TEXT)')
 return c

def seed():
 rng=random.Random(42)
 vendors=[{'id':f'V{i:03}', 'name':n,'bank':('BANK-77' if i in [1,2] else f'BANK-{i:02}'),'address':('14 Industrial Estate' if i in [1,2] else f'{i*9} Business Park')} for i,n in enumerate(['Aster Electrical','Meridian Supplies','Cobalt Industrial','Northstar Components','Vertex Engineering','Summit Logistics','Orion Materials','Pioneer Systems'],1)]
 pos=[]; invoices=[]; deliveries=[]
 for i in range(1,61):
  q=rng.randint(10,30); price=rng.randint(900,1100); v=vendors[(i-1)%8]['id']
  p={'id':f'PO-{i:03}','vendor_id':v,'project':f'Campus {i%5+1}','category':'Circuit breaker','date':f'2026-11-{(i-1)%28+1:02}','quantity':q,'unit_price':price,'amount':q*price}
  pos.append(p); invoices.append({'id':f'INV-{i:03}','number':f'BILL-{i:03}','po_id':p['id'],'vendor_id':v,'quantity':q,'amount':q*price}); deliveries.append({'id':f'GRN-{i:03}','po_id':p['id'],'quantity':q,'final':True})
 for i,amt in enumerate([49000,48000,49500],61):
  pos.append({'id':f'PO-{i:03}','vendor_id':'V001','project':'Data Centre Alpha','category':'Circuit breaker','date':f'2026-12-0{i-60}','quantity':50,'unit_price':amt/50,'amount':amt})
  invoices.append({'id':f'INV-{i:03}','number':f'ALPHA-{i}','po_id':f'PO-{i:03}','vendor_id':'V001','quantity':50,'amount':amt})
  deliveries.append({'id':f'GRN-{i:03}','po_id':f'PO-{i:03}','quantity':30 if i==61 else 50,'final':True})
 invoices.append({**invoices[60],'id':'INV-064'})
 pos.append({'id':'PO-064','vendor_id':'V004','project':'Campus 4','category':'Circuit breaker','date':'2026-12-03','quantity':20,'unit_price':2100,'amount':42000})
 bids=[]
 for i in range(6):
  for j in range(3):
   bids.append({'id':f'BID-{i*3+j+1:03}','tender':f'T-{i+1:03}','vendor_id':f'V{j+1:03}','amount':100000+i*1000+(0 if j==i%3 else 15000+j*1000),'winner':j==i%3,'date':f'2026-10-{i+1:02}'})
 return {'vendors':vendors,'purchase_orders':pos,'invoices':invoices,'deliveries':deliveries,'bids':bids}
DATA=seed()

from engine import Dataset, LevelRequest, investigate, level_bids
from pydantic import ValidationError

def sample_dataset():
    payload={'schema_version':'1.0','provenance':'synthetic','currency':'INR'}
    for table,rows in DATA.items():
        payload[table]=[{**r,'source':{'document':'synthetic/'+table+'.json','row':i+1}} for i,r in enumerate(rows)]
    return Dataset.model_validate(payload)

def analyze():
    result=investigate(sample_dataset())
    with db() as c:
        for event in c.execute('SELECT * FROM events ORDER BY id'):
            for case in result['cases']:
                if event['case_id']==case['id']: case['status']=event['action']
    result['summary']['open_cases']=sum(c['status'] not in ['Dismissed','Resolved'] for c in result['cases'])
    return result

@app.get('/api/sample')
def sample(): return sample_dataset().model_dump(mode='json')

@app.post('/api/agents/integrity')
def integrity_agent(body:Dataset): return investigate(body,'integrity')

@app.post('/api/agents/reconciliation')
def reconciliation_agent(body:Dataset): return investigate(body,'reconciliation')

@app.post('/api/agents/investigate')
def suite_agent(body:Dataset): return investigate(body)

@app.post('/api/agents/bid-leveling')
def leveling_agent(body:LevelRequest): return level_bids(body)

@app.get('/health')
def health(): return {'status':'ok','schema_version':'1.0'}

@app.get('/')
def home(): return FileResponse(ROOT/'static/index.html')
@app.get('/api/data')
def data(): return {k:v for k,v in sample_dataset().model_dump(mode='json').items() if isinstance(v,list)}
@app.get('/api/analysis')
def analysis(): return analyze()
@app.get('/api/export')
def export(): return JSONResponse({'dataset':sample_dataset().model_dump(mode='json'),'analysis':analyze(),'audit':audit()},headers={'Content-Disposition':'attachment; filename="procureguard-evidence.json"'})
class Action(BaseModel):
 action:str
 note:str=''
@app.post('/api/cases/{case_id}/action')
def action(case_id:str,body:Action):
 if case_id not in [c['id'] for c in analyze()['cases']]: raise HTTPException(404,'Unknown case')
 if body.action not in ['In review','Escalated (demo)','Dismissed','Resolved']: raise HTTPException(400,'Invalid action')
 if len(body.note)>2000: raise HTTPException(400,'Note too long')
 with db() as c:
  c.execute('BEGIN IMMEDIATE')
  last=c.execute('SELECT hash FROM events ORDER BY id DESC LIMIT 1').fetchone()
  event={'time':datetime.now(timezone.utc).isoformat(),'case_id':case_id,'action':body.action,'note':body.note,'previous':last['hash'] if last else 'GENESIS'}
  digest=hashlib.sha256(json.dumps(event,sort_keys=True).encode()).hexdigest()
  c.execute('INSERT INTO events(time,case_id,action,note,previous,hash) VALUES (?,?,?,?,?,?)',(*event.values(),digest))
 return {'ok':True,'hash':digest}
@app.get('/api/audit')
def audit():
 with db() as c: rows=[dict(r) for r in c.execute('SELECT * FROM events ORDER BY id')]
 previous='GENESIS'; valid=True
 for r in rows:
  event={k:r[k] for k in ['time','case_id','action','note','previous']}
  valid=valid and r['previous']==previous and hashlib.sha256(json.dumps(event,sort_keys=True).encode()).hexdigest()==r['hash']; previous=r['hash']
 return {'events':rows,'chain_valid':valid,'limitation':'Local hash chain, not blockchain. No independent anchor; full rewrite or tail deletion is not detectable.'}
class Question(BaseModel):
 case_id:str
 question:str
@app.post('/api/copilot')
def copilot(body:Question):
 case=next((c for c in analyze()['cases'] if c['id']==body.case_id),None)
 if not case: raise HTTPException(404,'Unknown case')
 q=body.question.lower()
 if any(w in q for w in ['why','flag','explain','evidence']): answer=case['explanation']
 elif any(w in q for w in ['next step','next check','check next','check','investigate','action']): answer=case['next_step']
 elif any(w in q for w in ['alternative','innocent','legitimate','false']): answer=case['alternative']
 else: answer='The offline assistant supports: why this was flagged, evidence, next checks, and alternative explanations. It cannot establish fraud or answer questions outside this case.'
 return {'answer':answer,'evidence_ids':case['evidence_ids'],'sources':case['sources'],'confidence':case['confidence'],'human_review_required':True,'mode':'Deterministic evidence assistant; no LLM connected'}

@app.get('/api/examples/bids')
def bid_example(): return json.loads((ROOT/'examples/bid-leveling.json').read_text())

@app.get('/api/evaluation')
def evaluation(): return json.loads((ROOT/'submission/evaluation.json').read_text())

@app.get('/download/{name}')
def download(name:str):
    allowed={'ProcureGuard-submission.zip':ROOT/'submission/ProcureGuard-submission.zip','ProcureGuard-pitch.pptx':ROOT/'submission/ProcureGuard-pitch.pptx','ProcureGuard-pitch.pdf':ROOT/'submission/ProcureGuard-pitch.pdf','ProcureGuard-demo.mp4':ROOT/'submission/ProcureGuard-demo.mp4'}
    path=allowed.get(name)
    if not path or not path.exists(): raise HTTPException(404,'Artifact not available')
    return FileResponse(path,filename=name)
