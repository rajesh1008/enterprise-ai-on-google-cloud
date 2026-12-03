"""Deterministic synthetic financial accounting; no provider calls or actual prices."""
from dataclasses import dataclass, asdict
from fractions import Fraction
from collections import defaultdict
import sqlite3, json, math

# Integer micro-GBP per unit, explicitly fictional. Reasoning is a disjoint output bucket.
RATES = {'input': 2, 'cached': 1, 'output': 8, 'thought': 8,
         'tool': 2000, 'retrieval': 1000, 'storage_mib_hour': 2,
         'network_mib': 30, 'accelerator_ms': 3, 'review_second': 10000}
DEPTS = ('retail', 'commercial', 'finance', 'risk', 'service', 'engineering')

def integer(x):
    if type(x) is not int or x < 0: raise ValueError('nonnegative integer required')
    return x

def price(usage, rates=RATES):
    if set(usage) - set(rates): raise ValueError('unknown meter')
    return sum(integer(q)*integer(rates[k]) for k,q in usage.items())

def token_usage(total_input, cached, total_output, thought):
    for x in (total_input,cached,total_output,thought): integer(x)
    if cached > total_input or thought > total_output: raise ValueError('inconsistent subset')
    return dict(input=total_input-cached,cached=cached,output=total_output-thought,thought=thought)

class Ledger:
    """Local serialised transaction boundary, not external exactly-once."""
    def __init__(self, path, budgets):
        self.db=sqlite3.connect(path, isolation_level=None)
        self.db.executescript('''CREATE TABLE IF NOT EXISTS budget(dept TEXT PRIMARY KEY, cap INTEGER);
        CREATE TABLE IF NOT EXISTS attempt(id TEXT PRIMARY KEY, dept TEXT NOT NULL, caseid TEXT NOT NULL, reserve INTEGER NOT NULL, state TEXT NOT NULL, usage TEXT, cost INTEGER);
        CREATE TABLE IF NOT EXISTS outcome(dept TEXT, caseid TEXT, verified INTEGER, PRIMARY KEY(dept,caseid));''')
        for d,cap in budgets.items():
            integer(cap)
            self.db.execute('INSERT OR IGNORE INTO budget VALUES (?,?)',(d,cap))
            if self.db.execute('SELECT cap FROM budget WHERE dept=?',(d,)).fetchone()[0]!=cap: raise ValueError('budget mismatch')
    def _tx(self,fn):
        self.db.execute('BEGIN IMMEDIATE')
        try:
            v=fn();self.db.execute('COMMIT');return v
        except BaseException:
            self.db.execute('ROLLBACK');raise
    def admit(self,id,dept,caseid,reserve):
        integer(reserve)
        def f():
            old=self.db.execute('SELECT dept,caseid,reserve FROM attempt WHERE id=?',(id,)).fetchone()
            if old:
                if old!=(dept,caseid,reserve): raise ValueError('id conflict')
                return True
            cap=self.db.execute('SELECT cap FROM budget WHERE dept=?',(dept,)).fetchone()
            if cap is None: return False
            used=self.db.execute('SELECT COALESCE(SUM(CASE WHEN state=\'settled\' THEN cost WHEN state IN (\'reserved\',\'unknown\') THEN reserve ELSE 0 END),0) FROM attempt WHERE dept=?',(dept,)).fetchone()[0]
            if used+reserve>cap[0]: return False
            self.db.execute('INSERT INTO attempt VALUES (?,?,?,?,\'reserved\',NULL,NULL)',(id,dept,caseid,reserve));return True
        return self._tx(f)
    def unknown(self,id):
        def f():
            row=self.db.execute('SELECT state FROM attempt WHERE id=?',(id,)).fetchone()
            if row is None or row[0] not in ('reserved','unknown'): raise ValueError('state')
            self.db.execute("UPDATE attempt SET state='unknown' WHERE id=?",(id,))
        self._tx(f)
    def settle(self,id,usage):
        cost=price(usage); payload=json.dumps(usage,sort_keys=True,separators=(',',':'))
        def f():
            row=self.db.execute('SELECT reserve,state,usage,cost FROM attempt WHERE id=?',(id,)).fetchone()
            if not row: raise ValueError('unknown attempt')
            if row[1]=='settled':
                if row[2]!=payload: raise ValueError('receipt conflict')
                return row[3]
            # Record actual cost even if it exceeds reservation; don't erase liabilities.
            self.db.execute("UPDATE attempt SET state='settled',usage=?,cost=? WHERE id=?",(payload,cost,id));return cost
        return self._tx(f)
    def verify(self,dept,caseid,verified):
        if type(verified) is not bool: raise ValueError('typed label')
        def f():
            old=self.db.execute('SELECT verified FROM outcome WHERE dept=? AND caseid=?',(dept,caseid)).fetchone()
            if old is not None and old[0]!=int(verified): raise ValueError('label conflict; explicit revision required')
            self.db.execute('INSERT OR IGNORE INTO outcome VALUES (?,?,?)',(dept,caseid,int(verified)))
        self._tx(f)
    def totals(self):
        return [dict(dept=d,cost=c,held=h,verified=v) for d,c,h,v in self.db.execute('''SELECT b.dept,COALESCE(a.cost,0),COALESCE(a.held,0),COALESCE(o.verified,0) FROM budget b LEFT JOIN (SELECT dept,SUM(COALESCE(cost,0)) cost,SUM(CASE WHEN state!='settled' THEN reserve ELSE 0 END) held FROM attempt GROUP BY dept) a ON a.dept=b.dept LEFT JOIN (SELECT dept,SUM(verified) verified FROM outcome GROUP BY dept) o ON o.dept=b.dept ORDER BY b.dept''')]

def allocate(total,weights):
    if type(total) is not int or not weights: raise ValueError('allocation')
    for x in weights.values(): integer(x)
    denom=sum(weights.values())
    if denom==0: raise ValueError('zero driver')
    absolute=abs(total); base={k:absolute*v//denom for k,v in weights.items()}
    order=sorted(weights,key=lambda k:(-(absolute*weights[k]%denom),k))
    for k in order[:absolute-sum(base.values())]:base[k]+=1
    return {k:v if total>=0 else -v for k,v in base.items()}

def reconcile(entries, invoice):
    """Independent fixture invoice by SKU; preserve all unmatched buckets."""
    predicted=defaultdict(int)
    for usage in entries:
        price(usage)
        for k,v in usage.items(): predicted[k]+=v*RATES[k]
    return {k:invoice.get(k,0)-predicted.get(k,0) for k in sorted(set(invoice)|set(predicted))}

@dataclass(frozen=True)
class Arm:
    name:str; cost:int; successes:int; enrolled:int; severe:int; p95_ms:int
    @property
    def unit_cost(self):return Fraction(self.cost,self.successes) if self.successes else None
    def eligible(self):return self.enrolled>0 and self.severe==0 and self.successes*100>=95*self.enrolled and self.p95_ms<=2000

def frontier(arms):
    valid=[a for a in arms if a.eligible() and a.unit_cost is not None]
    return [a.name for a in valid if not any(b.unit_cost<=a.unit_cost and b.successes* a.enrolled>=a.successes*b.enrolled and b.p95_ms<=a.p95_ms and (b.unit_cost<a.unit_cost or b.successes*a.enrolled>a.successes*b.enrolled or b.p95_ms<a.p95_ms) for b in valid)]

def deployment(volume,capacity,fixed,variable,overflow,managed):
    for x in (volume,capacity,fixed,variable,overflow,managed):integer(x)
    used=min(volume,capacity)
    return {'volume':volume,'managed':volume*managed,'self_hosted':fixed+used*variable+max(0,volume-capacity)*overflow,'utilisation':float(Fraction(used,capacity)) if capacity else None}

def npv(initial,annual,discount):
    if discount<=-1:raise ValueError('discount')
    return -initial+sum(v/(1+discount)**i for i,v in enumerate(annual,1))

def business_case(volume,adoption,minutes,loaded_hour,realisation,annual_cost,initial,discount=.10):
    if not 0<=adoption<=1 or not 0<=realisation<=1:raise ValueError('fraction')
    gross=volume*adoption*minutes/60*loaded_hour*realisation
    net=gross-annual_cost
    return {'realised_capacity_value':round(gross,2),'annual_net':round(net,2),'npv_3y':round(npv(initial,[net]*3,discount),2),'simple_payback_years':round(initial/net,3) if net>0 else None}

def emissions(energy_wh, intensity_g_per_kwh, embodied_g, successes):
    for x in (energy_wh,intensity_g_per_kwh,embodied_g,successes):integer(x)
    return {'g_total':float(Fraction(energy_wh*intensity_g_per_kwh,1000)+embodied_g),'g_per_success':float((Fraction(energy_wh*intensity_g_per_kwh,1000)+embodied_g)/successes) if successes else None}
