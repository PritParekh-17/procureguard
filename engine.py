"""Input-driven procurement specialists. No vendor names or expected answers in detection."""
from pydantic import BaseModel, ConfigDict, Field, model_validator
from datetime import date
from typing import Literal
from collections import defaultdict
from decimal import Decimal
import hashlib, json, statistics, time
from sklearn.ensemble import IsolationForest

class Strict(BaseModel):
    model_config=ConfigDict(extra='forbid',allow_inf_nan=False)
class Source(Strict):
    document:str=Field(min_length=1,max_length=300)
    row:int=Field(ge=1)
    page:int|None=Field(default=None,ge=1)
class Record(Strict):
    id:str=Field(min_length=1,max_length=100)
    source:Source
class Vendor(Record):
    name:str=Field(min_length=1,max_length=200)
    bank:str|None=None
    address:str|None=None
class PO(Record):
    vendor_id:str
    project:str
    category:str
    date:date
    quantity:float=Field(gt=0)
    unit_price:float=Field(ge=0)
    amount:float=Field(ge=0)
    unit:str='each'
class Invoice(Record):
    number:str
    po_id:str
    vendor_id:str
    quantity:float=Field(gt=0)
    amount:float=Field(ge=0)
class Delivery(Record):
    po_id:str
    quantity:float=Field(ge=0)
    final:bool
class Bid(Record):
    tender:str
    vendor_id:str
    amount:float=Field(ge=0)
    winner:bool
    date:date
class Policy(Strict):
    approval_threshold:float=Field(default=50000,gt=0)
    near_threshold_ratio:float=Field(default=.9,gt=0,lt=1)
    window_days:int=Field(default=7,ge=1,le=90)
    price_ratio:float=Field(default=1.5,gt=1)
    minimum_price_peers:int=Field(default=5,ge=3)
class Dataset(Strict):
    schema_version:Literal['1.0']='1.0'
    provenance:Literal['synthetic','user-supplied']='synthetic'
    currency:str=Field(default='INR',pattern='^[A-Z]{3}$')
    vendors:list[Vendor]=Field(max_length=500)
    purchase_orders:list[PO]=Field(max_length=2000)
    invoices:list[Invoice]=Field(default_factory=list,max_length=4000)
    deliveries:list[Delivery]=Field(default_factory=list,max_length=4000)
    bids:list[Bid]=Field(default_factory=list,max_length=2000)
    policy:Policy=Field(default_factory=Policy)
    @model_validator(mode='after')
    def references(self):
        allrows=[*self.vendors,*self.purchase_orders,*self.invoices,*self.deliveries,*self.bids]
        if len({r.id for r in allrows})!=len(allrows): raise ValueError('All record IDs must be globally unique')
        vs={v.id for v in self.vendors}; ps={p.id:p for p in self.purchase_orders}
        for r in [*self.purchase_orders,*self.invoices,*self.bids]:
            if r.vendor_id not in vs: raise ValueError(f'{r.id}: unknown vendor_id')
        for r in [*self.invoices,*self.deliveries]:
            if r.po_id not in ps: raise ValueError(f'{r.id}: unknown po_id')
        for i in self.invoices:
            if ps[i.po_id].vendor_id!=i.vendor_id: raise ValueError(f'{i.id}: invoice vendor differs from PO')
        for p in self.purchase_orders:
            if abs(Decimal(str(p.quantity))*Decimal(str(p.unit_price))-Decimal(str(p.amount)))>Decimal('.02'): raise ValueError(f'{p.id}: amount must equal quantity × unit_price; exclude tax/freight')
        return self

def norm(s): return ''.join((s or '').upper().split())
def source(r): return {'record_id':r.id,**r.source.model_dump(exclude_none=True)}
def finding(kind,title,records,score,confidence,exposure,why,next_step,alternative,vendors=None):
    ids=sorted(set(r.id for r in records))
    identity=json.dumps([kind,ids],sort_keys=True)
    return {'id':'PG-'+hashlib.sha256(identity.encode()).hexdigest()[:10].upper(),'type':kind,'title':title,'vendors':vendors or sorted(set(getattr(r,'vendor_id',r.id) for r in records if isinstance(r,(Vendor,PO,Invoice,Bid)))),'evidence_ids':ids,'sources':[source(r) for r in records],'risk_score':score,'severity':'High' if score>=75 else 'Medium','confidence':confidence,'confidence_basis':'Heuristic confidence in the observed indicator, not a fraud probability; not calibrated on real-world labels.','exposure':round(exposure,2),'explanation':why,'next_step':next_step,'alternative':alternative,'status':'Open','human_review_required':True}

def investigate(d:Dataset,specialist='all'):
    start=time.perf_counter(); cases=[]; edges=[]; warnings=[]; trace=[]
    vs=d.vendors; ps=d.purchase_orders; ins=d.invoices; ds=d.deliveries; pol=d.policy
    if specialist in ['all','integrity']:
        trace.append({'tool':'integrity','input_records':len(vs)+len(ps)+len(ins)+len(d.bids)})
        banks=defaultdict(list)
        for v in vs:
            if norm(v.bank): banks[norm(v.bank)].append(v)
            else: warnings.append({'record_id':v.id,'message':'Bank identifier absent; relationship coverage reduced','source':source(v)})
        for bank,group in banks.items():
            if len(group)<2: continue
            for v in group[1:]: edges.append({'source':group[0].id,'target':v.id,'label':'Exact normalized bank identifier','evidence_ids':[group[0].id,v.id]})
            cases.append(finding('Vendor connection','Suppliers share a payment destination',group,80,.98,0,'Two or more supplied vendor records share the same nonempty normalized bank token.','Confirm ownership and bank details independently.','Group companies or a payment service may legitimately share an account.'))
        groups=defaultdict(list)
        for p in ps: groups[(p.vendor_id,p.project,p.category,p.unit)].append(p)
        for key,items in groups.items():
            eligible=sorted([p for p in items if pol.approval_threshold*pol.near_threshold_ratio<=p.amount<pol.approval_threshold],key=lambda p:(p.date,p.id))
            emitted=set()
            for p in eligible:
                window=[q for q in eligible if 0<=(q.date-p.date).days<=pol.window_days]
                ids=frozenset(q.id for q in window)
                if len(window)<2 or sum(q.amount for q in window)<=pol.approval_threshold or ids<=emitted: continue
                emitted.update(ids)
                total=sum(q.amount for q in window)
                cases.append(finding('Split purchase','Purchases cluster below approval threshold',window,88,.80,total,f'{len(window)} POs total {d.currency} {total:,.2f} in {pol.window_days} days; each falls below the configured {pol.approval_threshold:,.2f} threshold.','Review original requisitions and the applicable approval policy.','Separate urgent requirements can produce legitimate separate orders.'))
        seen=defaultdict(list)
        for i in ins: seen[(i.vendor_id,norm(i.number),i.amount)].append(i)
        for key,items in seen.items():
            if len(items)>1 and key[1]: cases.append(finding('Duplicate invoice','Invoice reference submitted more than once',items,95,.98,sum(i.amount for i in items[1:]),'Same vendor, normalized invoice reference and amount occur repeatedly.','Check payment status and whether duplicates came from ingestion.','Duplicate records do not prove duplicate payment.'))
        for p in ps:
            peers=[q for q in ps if q.category==p.category and q.unit==p.unit and q.date<p.date]
            if len(peers)<pol.minimum_price_peers: continue
            median=statistics.median(q.unit_price for q in peers)
            if median>0 and p.unit_price>median*pol.price_ratio:
                cases.append(finding('Price anomaly','Unit price exceeds historical category median',[p,*peers],72,.65,(p.unit_price-median)*p.quantity,f'Unit price {p.unit_price:,.2f} is {p.unit_price/median:.2f}× the {len(peers)} earlier comparable-category records’ median {median:,.2f}.','Verify item specification, unit, tax, freight and quantity comparability.','Specifications, urgent freight or quantity discounts may differ.',vendors=[p.vendor_id]))
        tenders=defaultdict(list)
        for b in d.bids: tenders[b.tender].append(b)
        cohorts=defaultdict(list)
        for tender,bids in tenders.items():
            winners=[b for b in bids if b.winner]
            if len(winners)!=1:
                warnings.append({'record_id':tender,'message':'Tender has zero or multiple winners; excluded from rotation checks','sources':[source(b) for b in bids]}); continue
            cohort=tuple(sorted(set(b.vendor_id for b in bids)))
            if len(cohort)>=2: cohorts[cohort].append((min(b.date for b in bids),tender,winners[0].vendor_id,bids))
        for cohort,events in cohorts.items():
            events.sort(); n=len(cohort)
            if len({e[0] for e in events})!=len(events):
                warnings.append({'message':'Co-bidding dates are ambiguous; rotation check withheld','sources':[source(b) for e in events for b in e[3]]}); continue
            for offset in range(max(0,len(events)-2*n+1)):
                window=events[offset:offset+2*n]; winners=[e[2] for e in window]
                if len(set(winners[:n]))==n and winners[:n]==winners[n:]:
                    rows=[b for e in window for b in e[3]]
                    cases.append(finding('Bid rotation','A bidder cohort repeats its winning sequence',rows,76,.65,0,f'{n} co-bidders repeat the same winning order over {2*n} tenders.','Inspect bids, capacity constraints and ownership relationships.','Specialization or resource constraints can create rotation.')); break
    if specialist in ['all','reconciliation']:
        trace.append({'tool':'reconciliation','input_records':len(ps)+len(ins)+len(ds)})
        for p in ps:
            receipts=[r for r in ds if r.po_id==p.id]; invoices=[i for i in ins if i.po_id==p.id]
            unique={}
            for i in invoices: unique.setdefault((i.vendor_id,norm(i.number),i.amount),i)
            invs=list(unique.values()); qty=sum(r.quantity for r in receipts); billed=sum(i.quantity for i in invs)
            if invs and not receipts:
                warnings.append({'record_id':p.id,'message':'Invoice has no receipt evidence; delivery finding withheld for human verification','sources':[source(p),*[source(i) for i in invs]]})
            if invs and receipts and billed>qty and any(r.final for r in receipts):
                cases.append(finding('Delivery mismatch','Billed quantity exceeds final receipts',[p,*invs,*receipts],85,.90,(billed-qty)*p.unit_price,f'Unique invoice quantities total {billed:g}; final recorded receipts total {qty:g} {p.unit}.','Confirm all receipts and whether remaining goods are in transit.','Missing or delayed receipt entry can explain the mismatch.'))
            elif invs and receipts and billed>qty:
                warnings.append({'record_id':p.id,'message':'Partial delivery only; wait for final receipt before mismatch verdict','sources':[source(r) for r in receipts]})
            if billed>p.quantity:
                cases.append(finding('Overbilling','Billed quantity exceeds ordered quantity',[p,*invs],90,.95,(billed-p.quantity)*p.unit_price,f'Unique invoices total {billed:g} units against {p.quantity:g} ordered.','Check approved change orders before payment.','An unrecorded approved variation may explain extra billing.'))
    ml=[]
    if specialist in ['all','integrity'] and len(ps)>=20:
        model=IsolationForest(n_estimators=80,contamination=.05,random_state=42,n_jobs=1)
        features=[[p.quantity,p.unit_price,p.amount] for p in ps]
        model.fit(features)
        ml=sorted([{'po_id':p.id,'anomaly_score':round(float(-s),5),'outlier':bool(s<0),'sources':[source(p)]} for p,s in zip(ps,model.decision_function(features))],key=lambda r:-r['anomaly_score'])[:5]
    elif specialist in ['all','integrity']: warnings.append({'message':'Fewer than 20 purchase orders: ML watchlist withheld'})
    encoded=d.model_dump_json(); digest=hashlib.sha256(encoded.encode()).hexdigest()
    return {'schema_version':'1.0','dataset_hash':digest,'provenance':d.provenance,'currency':d.currency,'cases':sorted(cases,key=lambda c:(-c['risk_score'],c['id'])),'edges':edges,'ml':ml,'warnings':warnings,'trace':trace,'confidence':min([c['confidence'] for c in cases],default=0),'confidence_basis':'Minimum indicator confidence; 0 means no positive assertion, not confidence that data is clean.','human_review_required':True,'decision':'review_required' if cases or warnings else 'no_configured_indicator_detected','summary':{'spend':round(sum(p.amount for p in ps),2),'records':sum(len(x) for x in [vs,ps,ins,ds,d.bids]),'vendors':len(vs),'open_cases':len(cases)},'threshold':pol.approval_threshold,'runtime':{'elapsed_ms':round((time.perf_counter()-start)*1000,2),'model':'scikit-learn IsolationForest (80 trees, random_state=42); deterministic specialists','external_api_cost_usd':0,'cost_scope':'No paid API calls. Local CPU, hosting and energy costs excluded.'}}

class Scope(Strict):
    code:str
    quantity:float=Field(gt=0)
    unit:str='each'
class QuoteLine(Record):
    code:str
    quantity:float=Field(ge=0)
    unit:str='each'
    amount:float=Field(ge=0)
    included:bool=True
class Quote(Record):
    vendor_id:str
    currency:str=Field(pattern='^[A-Z]{3}$')
    lines:list[QuoteLine]
    exclusions:list[str]=Field(default_factory=list)
class LevelRequest(Strict):
    schema_version:Literal['1.0']='1.0'
    currency:str=Field(default='INR',pattern='^[A-Z]{3}$')
    provenance:Literal['synthetic','user-supplied']='synthetic'
    scope:list[Scope]=Field(min_length=1,max_length=200)
    quotes:list[Quote]=Field(min_length=1,max_length=50)
    @model_validator(mode='after')
    def unique(self):
        if len({s.code for s in self.scope})!=len(self.scope): raise ValueError('Duplicate scope code')
        rows=[r for q in self.quotes for r in [q,*q.lines]]
        if len({r.id for r in rows})!=len(rows): raise ValueError('Quote and line IDs must be globally unique')
        for q in self.quotes:
            if len({l.code for l in q.lines})!=len(q.lines): raise ValueError('Duplicate quote line code')
        return self

def level_bids(req:LevelRequest):
    start=time.perf_counter(); rows=[]
    for q in req.quotes:
        lines={l.code:l for l in q.lines}; gaps=[]; refs=[source(q)]
        for s in req.scope:
            line=lines.get(s.code)
            if not line: gaps.append({'scope_code':s.code,'reason':'missing line','source':source(q)}); continue
            refs.append(source(line))
            if not line.included or line.quantity!=s.quantity or line.unit!=s.unit: gaps.append({'scope_code':s.code,'reason':'excluded or quantity/unit differs','source':source(line)})
        extra=[l.code for l in q.lines if l.code not in {s.code for s in req.scope}]
        if extra: gaps.append({'reason':'extra scope prevents like-for-like comparison','codes':extra,'source':source(q)})
        if q.currency!=req.currency: gaps.append({'reason':'currency differs; no FX rate supplied','source':source(q)})
        if q.exclusions: gaps.append({'reason':'commercial exclusions require review','exclusions':q.exclusions,'source':source(q)})
        rows.append({'quote_id':q.id,'vendor_id':q.vendor_id,'currency':q.currency,'quoted_total':round(sum(l.amount for l in q.lines if l.included),2),'comparable':not gaps,'gaps':gaps,'sources':refs,'confidence':.95 if not gaps else .5,'human_review_required':True})
    eligible=sorted([r for r in rows if r['comparable']],key=lambda r:(r['quoted_total'],r['quote_id']))
    return {'schema_version':'1.0','specialist':'bid_leveling','provenance':req.provenance,'comparison':rows,'lowest_comparable_quote':eligible[0]['quote_id'] if eligible else None,'decision':'review_comparable_quotes' if eligible else 'abstain_incomplete_scope','confidence':.95 if eligible else 0,'confidence_basis':'Deterministic completeness of supplied structured scope; excludes technical suitability and real-world validity.','human_review_required':True,'award_authorized':False,'sources':[source(q) for q in req.quotes],'runtime':{'elapsed_ms':round((time.perf_counter()-start)*1000,2),'model':'Deterministic scope comparison; no LLM','external_api_cost_usd':0,'cost_scope':'Local compute costs excluded.'}}
