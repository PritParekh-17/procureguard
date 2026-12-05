import json,tempfile,copy,random,time,statistics
from pathlib import Path
from fastapi.testclient import TestClient
from pydantic import ValidationError
import app
from engine import Dataset,LevelRequest,investigate,level_bids

checks=[]
def check(name,condition):
    assert condition,name
    checks.append(name)

def fixture(seed=1):
    rng=random.Random(seed); vendor='V-'+str(rng.randrange(1000,9999)); amt=rng.randrange(91,99)*100
    rows={'vendors':[{'id':vendor,'name':'SYNTHETIC fixture supplier','bank':'BANK-X'}], 'purchase_orders':[{'id':'P-A','vendor_id':vendor,'project':'Unseen project','category':'Cable','date':'2026-12-01','quantity':1,'unit_price':amt,'amount':amt},{'id':'P-B','vendor_id':vendor,'project':'Unseen project','category':'Cable','date':'2026-12-04','quantity':1,'unit_price':amt,'amount':amt}], 'invoices':[],'deliveries':[],'bids':[]}
    for table,records in rows.items():
        for i,r in enumerate(records): r['source']={'document':'test/'+table,'row':i+1}
    return {'provenance':'synthetic','currency':'INR','policy':{'approval_threshold':10000},**rows}

with tempfile.TemporaryDirectory() as tmp:
    old_root=app.ROOT;app.ROOT=Path(tmp);c=TestClient(app.app)
    a=c.get('/api/analysis').json(); cases={r['type']:r for r in a['cases']}
    check('six demo families',len(cases)==6)
    check('split amount',cases['Split purchase']['exposure']==146500)
    check('duplicate amount',cases['Duplicate invoice']['exposure']==49000)
    check('delivery amount',cases['Delivery mismatch']['exposure']==19600)
    cid=cases['Vendor connection']['id']
    check('unknown case rejected',c.post('/api/cases/unknown/action',json={'action':'Resolved'}).status_code==404)
    check('invalid action rejected',c.post(f'/api/cases/{cid}/action',json={'action':'INVALID'}).status_code==400)
    c.post(f'/api/cases/{cid}/action',json={'action':'In review','note':'verified'})
    check('audit chain valid',c.get('/api/audit').json()['chain_valid'])
    check('status persists',next(x for x in c.get('/api/analysis').json()['cases'] if x['id']==cid)['status']=='In review')
    check('unknown question abstains','offline assistant' in c.post('/api/copilot',json={'case_id':cid,'question':'Predict next year'}).json()['answer'])
    with app.db() as conn: conn.execute("UPDATE events SET note='edited' WHERE id=1")
    check('tampering detected',not c.get('/api/audit').json()['chain_valid'])
    app.ROOT=old_root
    check('homepage served',c.get('/').status_code==200)
    check('JSON export served',c.get('/api/export').status_code==200)
    for seed in range(20):
        f=fixture(seed);r=investigate(Dataset.model_validate(f))
        check(f'unseen split {seed}',any(c['type']=='Split purchase' for c in r['cases']))
        f['purchase_orders'][1]['date']='2026-12-20'
        check(f'outside-window control {seed}',not investigate(Dataset.model_validate(f))['cases'])
    f=fixture();f['purchase_orders'][1]['project']='Different project'
    check('project boundary',not investigate(Dataset.model_validate(f))['cases'])
    f=fixture();f['purchase_orders'][1]['id']='P-A'
    check('duplicate IDs rejected',c.post('/api/agents/investigate',json=f).status_code==422)
    f=fixture();f['purchase_orders'][0]['vendor_id']='missing'
    check('orphan vendor rejected',c.post('/api/agents/investigate',json=f).status_code==422)
    f=fixture();f['purchase_orders'][0]['amount']=-1
    check('negative amount rejected',c.post('/api/agents/investigate',json=f).status_code==422)
    f=fixture();f['purchase_orders'][0]['amount']=7
    check('inconsistent totals rejected',c.post('/api/agents/investigate',json=f).status_code==422)
    f=fixture();f['purchase_orders']=f['purchase_orders'][:1];v=f['vendors'][0]['id']
    f['invoices']=[{'id':'I-1','number':'INV-1','po_id':'P-A','vendor_id':v,'quantity':1,'amount':f['purchase_orders'][0]['amount'],'source':{'document':'test/invoice','row':1}}]
    r=investigate(Dataset.model_validate(f))
    check('missing receipt abstention',any('no receipt' in w['message'] for w in r['warnings']) and not r['cases'])
    f['deliveries']=[{'id':'D-1','po_id':'P-A','quantity':0,'final':False,'source':{'document':'test/receipts','row':1}}]
    check('partial delivery abstention',not investigate(Dataset.model_validate(f))['cases'])
    f['deliveries'][0]['final']=True
    check('final short delivery',any(x['type']=='Delivery mismatch' for x in investigate(Dataset.model_validate(f))['cases']))
    f['invoices'].append({**f['invoices'][0],'id':'I-2','number':'INV-2'})
    check('multiple invoice overbilling',any(x['type']=='Overbilling' for x in investigate(Dataset.model_validate(f))['cases']))
    f=fixture();f['vendors'].append({**f['vendors'][0],'id':'NEW','bank':'  bank-x  '})
    check('normalized bank match',any(x['type']=='Vendor connection' for x in investigate(Dataset.model_validate(f))['cases']))
    for v in f['vendors']: v['bank']=''
    check('empty bank not matched',not any(x['type']=='Vendor connection' for x in investigate(Dataset.model_validate(f))['cases']))
    f=fixture();d=Dataset.model_validate(f);first=investigate(d)['cases'][0]['id'];f['purchase_orders'].reverse()
    check('stable IDs on reorder',investigate(Dataset.model_validate(f))['cases'][0]['id']==first)
    q=json.loads((old_root/'examples/bid-leveling.json').read_text());r=level_bids(LevelRequest.model_validate(q))
    check('cheapest incomplete excluded',r['lowest_comparable_quote']=='Q-2')
    q['quotes']=q['quotes'][:1]
    check('incomplete bids abstain',level_bids(LevelRequest.model_validate(q))['decision']=='abstain_incomplete_scope')
    q=json.loads((old_root/'examples/bid-leveling.json').read_text());q['quotes'][1]['currency']='USD';q['quotes'][2]['lines'][0]['unit']='each'
    check('FX and unit mismatch abstain',level_bids(LevelRequest.model_validate(q))['lowest_comparable_quote'] is None)
    sample=app.sample_dataset();timings=[]
    for _ in range(5):
        start=time.perf_counter();r=investigate(sample);timings.append((time.perf_counter()-start)*1000)
    ids={x.id for rows in [sample.vendors,sample.purchase_orders,sample.invoices,sample.deliveries,sample.bids] for x in rows}
    check('all citations resolve',all(s['record_id'] in ids and s['row']>=1 for c in r['cases'] for s in c['sources']))
    report={'passed':len(checks),'failed':0,'checks':checks,'evaluation_scope':'Synthetic rule-level and API regression checks, including 20 unseen randomized split-purchase fixtures and 20 time-window controls. Not real-world accuracy or a held-out model benchmark.','benchmark':{'runs':5,'dataset_records':r['summary']['records'],'median_ms':round(statistics.median(timings),2),'max_ms':round(max(timings),2),'external_api_cost_usd':0,'compute_cost':'Not priced; local CPU and hosting excluded'}}
    (old_root/'submission/evaluation.json').write_text(json.dumps(report,indent=2))
    print(json.dumps({'passed':len(checks),'benchmark':report['benchmark']}))
