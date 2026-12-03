"""Halcyon synthetic analytics. No model, credentials, network or cloud access."""
from dataclasses import dataclass, asdict
from decimal import Decimal, ROUND_HALF_EVEN
from hashlib import sha256
from pathlib import Path
import json, sqlite3, re

class Refusal(ValueError): pass

def canonical(x): return json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=False)
def digest(x): return sha256(canonical(x).encode()).hexdigest()

# Measure names, additive components (numerator, optional denominator), units, owners.
CATALOG = {
 'revenue': (('interest','fees'),(), 'GBP', 'finance'),
 'profit': (('interest','fees','-opex','-credit_loss'),(), 'GBP','finance'),
 'opex': (('opex',),(), 'GBP','finance'),
 'credit_loss': (('credit_loss',),(), 'GBP','risk'),
 'cac': (('acquisition_cost',),('new_customers',), 'GBP/customer','growth'),
 'cost_to_serve': (('service_cost',),('service_events',), 'GBP/event','operations'),
 'cost_income_ratio': (('opex',),('interest','fees'), 'percent','finance'),
 'portfolio_balance': (('balance',),(), 'GBP','risk'),
}
DIMENSIONS={'branch':'branch','region':'region','product':'product','channel':'channel','month':'month'}
ADDITIVE=('interest','fees','opex','credit_loss','acquisition_cost','new_customers','service_cost','service_events','balance')
COUNT_COLUMNS={'new_customers','service_events'}
PERIODS=('2026-09','2026-10')
BRANCHES={'bank':('N1','S1'),'partner':('N1','W1')}

@dataclass(frozen=True)
class Principal:
    subject: str
    tenant: str
    branches: tuple[str,...]
    metrics: tuple[str,...]
    groups: tuple[str,...]
    purpose: str='cfo-report'
    revision: int=1
    max_work: int=10000
    max_rows: int=50

@dataclass(frozen=True)
class Plan:
    metric: str
    start: str
    end: str
    group: tuple[str,...]
    branch: str|None=None

CFO=Principal('cfo-bank','bank',BRANCHES['bank'],tuple(CATALOG),tuple(DIMENSIONS))
NORTH=Principal('north-manager','bank',('N1',),('revenue','opex','cost_to_serve'),('branch','product','channel','month'))

def parse(request, p):
    # This is a closed, typed logical AST, not a parser for arbitrary SQL.
    if type(request) is not dict or set(request)-{'metric','start','end','group','branch'}: raise Refusal('unknown request field')
    if p.purpose!='cfo-report' or p.tenant not in BRANCHES or not p.branches or not set(p.branches)<=set(BRANCHES[p.tenant]): raise Refusal('invalid trusted scope')
    metric=request.get('metric'); start=request.get('start'); end=request.get('end'); group=request.get('group',[]); branch=request.get('branch')
    if type(metric) is not str or metric not in CATALOG: raise Refusal('unknown or ambiguous metric: choose catalogue ID')
    if metric not in p.metrics: raise Refusal('metric denied')
    if type(start) is not str or type(end) is not str or start not in PERIODS or end not in PERIODS or start>end: raise Refusal('invalid closed reporting interval')
    if type(group) is not list or len(group)>2 or any(type(g) is not str or g not in DIMENSIONS or g not in p.groups for g in group) or len(set(group))!=len(group): raise Refusal('dimension denied')
    if metric=='portfolio_balance' and ('month' in group or start!=end): raise Refusal('choose one closing month for stock metric')
    if branch is not None and (type(branch) is not str or branch not in p.branches): raise Refusal('branch denied')
    return Plan(metric,start,end,tuple(group),branch)

def make_fixture():
    rows=[]; dims=[]; ledger={'bank/2026-09':420000,'bank/2026-10':644000,'partner/2026-09':6020000,'partner/2026-10':6244000}
    for ti,(tenant,branches) in enumerate(BRANCHES.items()):
      for bi,b in enumerate(branches):
        # One region reclassification at month boundary: historic facts use historic surrogate.
        for mi,m in enumerate(PERIODS):
          key=f'{tenant}/{b}/{m}'
          dims.append(dict(key=key,tenant=tenant,branch=b,region=('Central' if tenant=='bank' and b=='N1' and mi==1 else 'North' if b=='N1' else 'South' if b=='S1' else 'West'),start=m,end=PERIODS[mi+1] if mi+1<len(PERIODS) else '2026-11'))
          for pi,product in enumerate(('loans','deposits')):
           for ci,channel in enumerate(('branch','digital')):
            k=1+100*ti+10*bi+4*mi+2*pi+ci
            row=dict(id=f'{key}/{product}/{channel}',dim_key=key,tenant=tenant,month=m,product=product,channel=channel,interest=10000*k,fees=2000*k,opex=4500*k,credit_loss=500*k,acquisition_cost=1200*k,new_customers=k,service_cost=900*k,service_events=3*k,balance=100000*k,customer_ref=f'SYNTH-PRIVATE-{k}')
            rows.append(row)
    # Independent, hard-coded control totals are checked in the test suite.
    return {'version':'halcyon-cfo-fixture-v1','dimensions':dims,'facts':rows,'fixture_ledger_profit_pence':ledger}

def validate_fixture(f):
    dims={}; ids=set(); intervals={}; grain=set()
    for d in f['dimensions']:
        if d['key'] in dims or d['start']>=d['end'] or d['tenant'] not in BRANCHES or d['branch'] not in BRANCHES[d['tenant']]: raise Refusal('dimension key/interval violation')
        dims[d['key']]=d; intervals.setdefault((d['tenant'],d['branch']),[]).append((d['start'],d['end']))
    for spans in intervals.values():
        spans.sort()
        if any(a[1]>b[0] for a,b in zip(spans,spans[1:])): raise Refusal('overlapping SCD versions')
    for r in f['facts']:
        d=dims.get(r['dim_key']); g=(r['tenant'],r['month'],r['dim_key'],r['product'],r['channel'])
        if r['id'] in ids or g in grain: raise Refusal('duplicate fact/grain')
        if not d or d['tenant']!=r['tenant'] or not d['start']<=r['month']<d['end']: raise Refusal('orphan or wrong-time dimension')
        if any(type(r[k]) is not int or not 0<=r[k]<=10**12 for k in ADDITIVE): raise Refusal('invalid integer measure')
        ids.add(r['id']); grain.add(g)
    observed={}
    for r in f['facts']:
        k=r['tenant']+'/'+r['month']; observed[k]=observed.get(k,0)+r['interest']+r['fees']-r['opex']-r['credit_loss']
    if observed!=f['fixture_ledger_profit_pence']: raise Refusal('fixture financial control total mismatch')
    return dims

def trusted_scope(f, p, plan):
    dims=validate_fixture(f); out=[]
    for r in f['facts']:
        d=dims[r['dim_key']]
        if r['tenant']!=p.tenant or d['branch'] not in p.branches or (plan.branch and d['branch']!=plan.branch) or not plan.start<=r['month']<=plan.end: continue
        out.append({**{k:r[k] for k in ADDITIVE},'branch':d['branch'],'region':d['region'],'product':r['product'],'channel':r['channel'],'month':r['month']})
    return out

def compile_plan(plan):
    n,d,_,_=CATALOG[plan.metric]
    def expr(terms): return '+'.join(('(-'+t[1:]+')' if t.startswith('-') else t) for t in terms)
    select=list(plan.group)+['SUM('+expr(n)+') AS numerator']+(['SUM('+expr(d)+') AS denominator'] if d else [])+['COUNT(*) AS fact_count']
    return 'SELECT '+', '.join(select)+' FROM scoped_facts'+(' GROUP BY '+', '.join(plan.group)+' ORDER BY '+', '.join(plan.group) if plan.group else '')

def amount(n,d,unit):
    if n is None or (d is not None and d==0): return None
    if unit=='percent': v=Decimal(n)*100/Decimal(d)
    else: v=Decimal(n)/100/(Decimal(d) if d is not None else 1)
    return str(v.quantize(Decimal('0.01'),rounding=ROUND_HALF_EVEN))

def aggregate_reference(rows, plan):
    # Independently aggregate rows in Python, not SQL or generated SQL expressions.
    groups={}
    for row in rows: groups.setdefault(tuple(row[g] for g in plan.group),[]).append(row)
    if not plan.group and not groups: groups[()]=[]
    out=[]
    for key, rr in sorted(groups.items()):
        totals={k:sum(r[k] for r in rr) for k in ADDITIVE}
        revenue=totals['interest']+totals['fees']
        m=plan.metric; d=None
        if m=='revenue': n=revenue
        elif m=='profit': n=revenue-totals['opex']-totals['credit_loss']
        elif m=='opex': n=totals['opex']
        elif m=='credit_loss': n=totals['credit_loss']
        elif m=='portfolio_balance': n=totals['balance']
        elif m=='cac': n,d=totals['acquisition_cost'],totals['new_customers']
        elif m=='cost_to_serve': n,d=totals['service_cost'],totals['service_events']
        elif m=='cost_income_ratio': n,d=totals['opex'],revenue
        out.append((key,n if rr else None,d if rr else None,len(rr)))
    return out

def execute(f,request,p=CFO):
    plan=parse(request,p)
    # Bound global fixture validation/materialisation work before scanning, not just returned rows.
    # Illustrative unit charge, not a cloud byte or time estimate.
    work=len(f['facts'])*12+len(f['dimensions'])*8
    if work>p.max_work: raise Refusal('admission work budget exceeded')
    rows=trusted_scope(f,p,plan); sql=compile_plan(plan)
    n,d,unit,owner=CATALOG[plan.metric]
    columns=tuple(sorted(set(plan.group)|{x.lstrip('-') for x in n+d}))
    db=sqlite3.connect(':memory:')
    try:
      db.execute('CREATE TABLE scoped_facts ('+', '.join(c+(' TEXT' if c in DIMENSIONS else ' INTEGER') for c in columns)+')')
      db.executemany('INSERT INTO scoped_facts VALUES ('+','.join('?' for _ in columns)+')',[tuple(r[c] for c in columns) for r in rows]);db.commit()
      db.execute('PRAGMA query_only=ON')
      def auth(action,a,b,c,d):
        if action==sqlite3.SQLITE_SELECT:return sqlite3.SQLITE_OK
        if action==sqlite3.SQLITE_READ and a=='scoped_facts' and b in (*columns,''):return sqlite3.SQLITE_OK
        if action==sqlite3.SQLITE_FUNCTION and b.lower() in {'sum','count'}:return sqlite3.SQLITE_OK
        return sqlite3.SQLITE_DENY
      db.set_authorizer(auth)
      steps=[0]
      def limit(): steps[0]+=100;return int(steps[0]>100000)
      db.set_progress_handler(limit,100)
      result=db.execute(sql).fetchmany(p.max_rows+1)
      if len(result)>p.max_rows:raise Refusal('output row budget exceeded')
    finally: db.close()
    got=[]
    for rr in result:
        k=len(plan.group); got.append((tuple(rr[:k]),rr[k],rr[k+1] if d else None,rr[-1]))
    expected=aggregate_reference(rows,plan)
    if got!=expected:raise Refusal('numeric reconciliation mismatch')
    values=[{'group':dict(zip(plan.group,k)), 'numerator':num,'denominator':den,'fact_count':count,'value':amount(num,den,unit)} for k,num,den,count in got]
    return {'metric':plan.metric,'metric_revision':'cfo-v1','owner':owner,'unit':unit,'interval':[plan.start,plan.end],'snapshot':f['version'],'snapshot_sha256':digest(f),'scope_sha256':digest(asdict(p)),'query_sha256':digest({'sql':sql,'plan':asdict(plan)}),'sql':sql,'rows':values,'scoped_fact_count':len(rows),'admission_work_units':work,'reconciliation':'PASS: scoped SQL components match Python reference','execution':'EXECUTED-LOCAL / synthetic fixture'}

def demo():
    f=make_fixture(); examples={m:execute(f,{'metric':m,'start':'2026-09','end':'2026-09' if m=='portfolio_balance' else '2026-10'}) for m in CATALOG}
    examples['historical_regions']=execute(f,{'metric':'revenue','start':'2026-09','end':'2026-10','group':['region']})
    examples['branch_scope']=execute(f,{'metric':'revenue','start':'2026-09','end':'2026-10','group':['branch']},NORTH)
    return {'fixture_sha256':digest(f),'fact_count':len(f['facts']),'dimension_count':len(f['dimensions']),'sqlite_version':sqlite3.sqlite_version,'examples':examples,'limits':['deterministic structured plans, no model','local in-memory synthetic database','no cloud or real customer data','no multi-user inference or timing assurance','fixture ledger not independent production source']}
if __name__=='__main__': print(json.dumps(demo(),indent=2,sort_keys=True,ensure_ascii=False))
