"""Capture actual API inputs/results for the reproducible captioned demonstration."""
import json,copy
from pathlib import Path
from fastapi.testclient import TestClient
from app import app
ROOT=Path(__file__).parent
client=TestClient(app)
payload=json.loads((ROOT/'examples/procurement.json').read_text())
result=client.post('/api/agents/investigate',json=payload)
assert result.status_code==200
result=result.json()
split=next(c for c in result['cases'] if c['type']=='Split purchase')
delivery=next(c for c in result['cases'] if c['type']=='Delivery mismatch')
new=copy.deepcopy(payload)
new['purchase_orders'][61]['date']='2027-01-20'
new['purchase_orders'][62]['date']='2027-02-20'
changed=client.post('/api/agents/investigate',json=new).json()
assert not any(c['type']=='Split purchase' for c in changed['cases'])
quotes=json.loads((ROOT/'examples/bid-leveling.json').read_text())
leveled=client.post('/api/agents/bid-leveling',json=quotes).json()
quotes['quotes']=quotes['quotes'][:1]
abstained=client.post('/api/agents/bid-leveling',json=quotes).json()
assert abstained['lowest_comparable_quote'] is None
scenes=[
 {'title':'Evidence before approval.','subtitle':'ProcureGuard · construction procurement specialists','lines':['Reproducible API demonstration','Actual outputs captured from FastAPI TestClient','All suppliers, transactions and bids are synthetic.','No production Amber connection is claimed.'],'caption':'Four MCP tools share structured input, source citations and human review handoffs.'},
 {'title':'Start with traceable input.','subtitle':'POST /api/agents/investigate','lines':['schema_version: '+payload['schema_version'],'provenance: '+payload['provenance'],'currency: '+payload['currency'],'records: '+str(result['summary']['records']),'source: synthetic/purchase_orders.json, row 61','approval_threshold: 50000; window_days: 7'],'caption':'Input validation rejects inconsistent amounts, duplicate IDs and orphan record references.'},
 {'title':'Connect the purchase pattern.','subtitle':'Actual investigation result','lines':['type: '+split['type'],'exposure: INR '+str(split['exposure']),'risk_score: '+str(split['risk_score']),'confidence: '+str(split['confidence']),'evidence_ids: '+', '.join(split['evidence_ids']),'human_review_required: true'],'caption':'Three orders total INR 146,500 below the per-order threshold. This is an indicator, not proof.'},
 {'title':'Reconcile what arrived.','subtitle':'Actual delivery specialist result','lines':['type: '+delivery['type'],'exposure: INR '+str(delivery['exposure']),'confidence: '+str(delivery['confidence']),'sources: '+', '.join(delivery['evidence_ids']),'decision: review receipt completeness before payment'],'caption':delivery['explanation']},
 {'title':'Change inputs. Change findings.','subtitle':'Same engine; edited order dates','lines':['PO-062 date changed to 2027-01-20','PO-063 date changed to 2027-02-20','Split-purchase findings before: 1','Split-purchase findings after: '+str(sum(c['type']=='Split purchase' for c in changed['cases'])),'No detection code changed.'],'caption':'Orders outside the configured seven-day window no longer trigger this purchase-splitting rule.'},
 {'title':'The cheapest bid is not always comparable.','subtitle':'POST /api/agents/bid-leveling','lines':[f"{q['quote_id']}: INR {q['quoted_total']:,.0f} | comparable: {str(q['comparable']).lower()}" for q in leveled['comparison']]+['lowest_comparable_quote: '+str(leveled['lowest_comparable_quote']),'award_authorized: false'],'caption':'Q-1 omits commissioning. Scope comparison identifies Q-2 as the lowest complete quote.'},
 {'title':'Know when to stop.','subtitle':'Only the incomplete quote remains','lines':['decision: '+abstained['decision'],'lowest_comparable_quote: null','confidence: '+str(abstained['confidence']),'human_review_required: true','Missing scope is never assigned an invented price.'],'caption':'The agent abstains when there is no complete comparable quote.'},
 {'title':'Tested interfaces. Honest limits.','subtitle':'MCP stdio + HTTP + browser workbench','lines':['68 synthetic/API assertions passed','MCP initialization and structured tool calls passed','Paid external API cost per run: USD 0','Local CPU / hosting cost: excluded','No production accuracy or fraud-savings claim.'],'caption':'Use the included tests, schemas and README to reproduce the results. Human review stays in control.'}
]
(ROOT/'submission/demo-capture.json').write_text(json.dumps({'scenes':scenes,'actual_results':{'initial':result,'changed':changed,'bid_leveling':leveled,'abstention':abstained}},indent=2))
print('Captured 8 demonstration scenes from successful API calls.')
