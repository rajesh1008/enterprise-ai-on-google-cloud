"""Local synthetic FinOps control exercise. No provider, real model or real currency data."""
from dataclasses import dataclass
from fractions import Fraction as F
from datetime import date
from collections import defaultdict
from hashlib import sha256
from pathlib import Path
import json, sqlite3

@dataclass(frozen=True)
class Tariff:
    id: str
    start: date
    end: date
    sku: str
    unit: str
    rate: int  # fictional micro-USD per unit

def quote(tariffs, day, sku, unit, quantity):
    if type(quantity) is not int or quantity < 0: raise ValueError('quantity')
    matches=[t for t in tariffs if t.start<=day<t.end and (t.sku,t.unit)==(sku,unit)]
    if len(matches)!=1: raise ValueError('missing or overlapping tariff')
    t=matches[0]
    if type(t.rate) is not int or t.rate<0: raise ValueError('rate')
    return t.id, quantity*t.rate

class Close:
    """Append-only source rows with explicit correction links; trusted import, not provider authentication."""
    def __init__(self,path):
        self.db=sqlite3.connect(path)
        self.db.execute('CREATE TABLE IF NOT EXISTS lines(id TEXT PRIMARY KEY, body TEXT NOT NULL)')
    def add(self,row):
        required={'id','usage_month','invoice_month','sku','kind','amount_usd_micro','fx_num','fx_den','corrects'}
        if set(row)!=required: raise ValueError('schema')
        for month in ('usage_month','invoice_month'):
            s=row[month]
            if len(s)!=6 or not s.isdigit() or not 1<=int(s[4:])<=12: raise ValueError('month')
        if row['kind'] not in ('charge','credit','reversal','replacement','tax'): raise ValueError('kind')
        if any(type(row[k]) is not int for k in ('amount_usd_micro','fx_num','fx_den')) or min(row['fx_num'],row['fx_den'])<=0: raise ValueError('money')
        if row['kind'] in ('credit','reversal') and row['amount_usd_micro']>0: raise ValueError('sign')
        if row['kind'] in ('charge','replacement','tax') and row['amount_usd_micro']<0: raise ValueError('sign')
        s=json.dumps(row,sort_keys=True,separators=(',',':'))
        with self.db:
            # Serialize validation and insertion across writers.
            self.db.execute('BEGIN IMMEDIATE')
            old=self.db.execute('SELECT body FROM lines WHERE id=?',(row['id'],)).fetchone()
            if old:
                if old[0]!=s: raise ValueError('conflicting replay')
                return False
            if row['kind'] in ('reversal','replacement'):
                target=self.db.execute('SELECT body FROM lines WHERE id=?',(row['corrects'],)).fetchone()
                if not target: raise ValueError('missing correction target')
                orig=json.loads(target[0])
                if orig['kind'] not in ('charge','replacement') or (orig['sku'],orig['usage_month'])!=(row['sku'],row['usage_month']): raise ValueError('correction scope')
                existing=[json.loads(x[0]) for x in self.db.execute('SELECT body FROM lines')]
                if any(x['corrects']==row['corrects'] and x['kind']==row['kind'] for x in existing): raise ValueError('duplicate correction')
                if row['kind']=='reversal' and row['amount_usd_micro']!=-orig['amount_usd_micro']: raise ValueError('not full reversal')
                if row['kind']=='replacement' and not any(x['corrects']==row['corrects'] and x['kind']=='reversal' for x in existing): raise ValueError('replacement before reversal')
            elif row['corrects'] is not None: raise ValueError('unexpected correction target')
            self.db.execute('INSERT INTO lines VALUES (?,?)',(row['id'],s));return True
    def totals(self,axis):
        if axis not in ('invoice_month','usage_month'): raise ValueError('axis')
        totals=defaultdict(F)
        for body, in self.db.execute('SELECT body FROM lines'):
            r=json.loads(body);totals[r[axis],r['sku']]+=F(r['amount_usd_micro']*r['fx_num'],r['fx_den'])
        return dict(totals)
    def reconcile(self,invoice):
        actual=self.totals('invoice_month'); return {k:invoice.get(k,F(0))-actual.get(k,F(0)) for k in sorted(set(invoice)|set(actual))}

def cache_trace(requests,ttl,write,hit,uncached,storage_per_tick):
    """Logical time. Keys must already be authority/version scoped; no real model cache."""
    if ttl<=0 or min(write,hit,uncached,storage_per_tick)<0:raise ValueError('cache config')
    cache={};cost=0;hits=0;misses=0;last=-1
    for tick,key in requests:
        if tick<last:raise ValueError('unordered trace')
        last=tick
        if tick<cache.get(key,-1):hits+=1;cost+=hit
        else:misses+=1;cache[key]=tick+ttl;cost+=write+ttl*storage_per_tick
    return dict(hits=hits,misses=misses,cost=cost,baseline=len(requests)*uncached)

def schedule(jobs,workers):
    """Executed deterministic logical FIFO scheduler; jobs=(id,arrival,service,deadline)."""
    if type(workers) is not int or workers<=0:raise ValueError('workers')
    available=[0]*workers;result=[];busy=0;ids=set()
    for id,arrival,service,deadline in sorted(jobs,key=lambda x:(x[1],x[0])):
        if id in ids or arrival<0 or service<=0 or deadline<arrival:raise ValueError('job')
        ids.add(id);w=min(range(workers),key=lambda k:(available[k],k));start=max(arrival,available[w]);end=start+service
        if end>deadline:result.append(dict(id=id,status='deadline_refused',start=None,end=None));continue
        available[w]=end;busy+=service;result.append(dict(id=id,status='completed',start=start,end=end))
    horizon=max(available);return dict(jobs=result,busy=busy,horizon=horizon,utilisation=str(F(busy,workers*horizon)) if horizon else None)

def quality_gate(rows,thresholds):
    counts=defaultdict(lambda:[0,0,0,0]);cost=0
    for risk,outcome,severe,amount in rows:
        if risk not in thresholds or outcome not in ('success','failure','pending') or type(severe) is not bool or type(amount) is not int or amount<0:raise ValueError('outcome')
        c=counts[risk];c[0]+=1;c[1]+=outcome=='success';c[2]+=outcome=='pending';c[3]+=severe;cost+=amount
    ok=all(r in counts and F(counts[r][1],counts[r][0])>=thresholds[r] and counts[r][3]==0 for r in thresholds)
    successes=sum(c[1] for c in counts.values());return dict(pass_gate=ok,counts=dict(counts),cost=cost,cost_per_success=str(F(cost,successes)) if successes else None)

def portfolio(scenarios):
    """Joint scenario values, explicit probabilities; not inferred or independent risks."""
    if any(p<0 for p,_ in scenarios) or sum(p for p,_ in scenarios)!=1:raise ValueError('probabilities')
    return dict(expected_npv=str(sum(p*v for p,v in scenarios)),loss_probability=str(sum(p for p,v in scenarios if v<0)),worst=min(v for p,v in scenarios if p>0))

def cohort(rows):
    """One enrolled employee per row; overlap is rejected. Value requires finance evidence."""
    ids=set();active=verified=reviewed=pending=realised=0
    for id,used,outcome,review_required,review_done,value,finance_approved in rows:
        if id in ids or outcome not in ('success','failure','pending') or any(type(x) is not bool for x in (used,review_required,review_done,finance_approved)) or type(value) is not int or value<0:raise ValueError('cohort')
        ids.add(id);active+=used;pending+=outcome=='pending';reviewed+=review_required and review_done
        eligible=used and outcome=='success' and (not review_required or review_done)
        verified+=eligible;realised+=value if eligible and finance_approved else 0
    return dict(enrolled=len(ids),active=active,verified=verified,reviewed=reviewed,pending=pending,approved_value=realised)

def prior_receipts(root):
    p=root/'ch26_assurance_C229.json';e=root/'ch30_eval_integrated_C231.json'
    a=json.loads(p.read_text());b=json.loads(e.read_text())
    assert sum(a['allocated_total'].values())==a['allocation_conservation']==sum(a['direct_micro_gbp'].values())+a['shared_pool']+a['credit_pool']
    return dict(platform_sha=sha256(p.read_bytes()).hexdigest(),eval_sha=sha256(e.read_bytes()).hexdigest(),platform_allocation=a['allocation_conservation'],contract_passes=b['contracts_passed'],canary=b['canary']['action'])

def batch_trace(jobs, window, service, unit_cost, fallback_cost):
    """Fixed tumbling windows; a miss falls back only if immediate completion is feasible."""
    if window<=0 or service<=0 or min(unit_cost,fallback_cost)<0:raise ValueError('batch config')
    rows=[];seen=set();cost=0
    for id,arrival,deadline in jobs:
        if id in seen or arrival<0 or deadline<arrival:raise ValueError('batch job')
        seen.add(id);dispatch=(arrival//window+1)*window;end=dispatch+service
        if end<=deadline:route='batch';cost+=unit_cost
        elif arrival+service<=deadline:route='fallback';end=arrival+service;cost+=fallback_cost
        else:route='refuse';end=None
        rows.append(dict(id=id,route=route,end=end))
    return dict(rows=rows,cost=cost)
