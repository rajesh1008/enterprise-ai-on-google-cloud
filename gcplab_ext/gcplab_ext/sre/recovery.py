"""Local synthetic SRE lab. Two logical regions, not independent failure domains.
Coordinator and fenced refund ledger share one SQLite transaction boundary.
Letter service is separate and deliberately lacks idempotent dispatch.
"""
from __future__ import annotations
import sqlite3, time, json, tempfile, hashlib
from pathlib import Path
from contextlib import contextmanager
from fractions import Fraction

class Denied(Exception): pass
class Crash(Exception): pass

@contextmanager
def tx(path):
    db=sqlite3.connect(path,timeout=5,isolation_level=None)
    db.row_factory=sqlite3.Row
    try:
        db.execute('BEGIN IMMEDIATE'); yield db; db.commit()
    except BaseException:
        db.rollback(); raise
    finally: db.close()

class Recovery:
    def __init__(self, root):
        self.root=Path(root); self.root.mkdir(parents=True,exist_ok=True)
        self.db=self.root/'workflow.db'; self.sink=self.root/'letters.db'
        with tx(self.db) as d:
            d.execute('CREATE TABLE IF NOT EXISTS authority (id INTEGER PRIMARY KEY CHECK(id=1), region TEXT, fence INTEGER)')
            d.execute("INSERT OR IGNORE INTO authority VALUES (1,'A',1)")
            d.execute('CREATE TABLE IF NOT EXISTS cases (id TEXT PRIMARY KEY, amount INTEGER NOT NULL CHECK(amount>0), approved INTEGER NOT NULL, phase TEXT NOT NULL, version INTEGER NOT NULL)')
            d.execute('CREATE TABLE IF NOT EXISTS ledger (id TEXT PRIMARY KEY REFERENCES cases(id), amount INTEGER NOT NULL)')
            d.execute('CREATE TABLE IF NOT EXISTS audit (seq INTEGER PRIMARY KEY, kind TEXT, case_id TEXT, fence INTEGER)')
        with tx(self.sink) as d:
            d.execute('CREATE TABLE IF NOT EXISTS delivered (receipt INTEGER PRIMARY KEY, case_id TEXT, amount INTEGER)')
    def _auth(self,d,region,fence):
        row=d.execute('SELECT region,fence FROM authority').fetchone()
        if tuple(row)!=(region,fence): raise Denied('stale owner')
    def _audit(self,d,kind,cid,fence):
        d.execute('INSERT INTO audit(kind,case_id,fence) VALUES (?,?,?)',(kind,cid,fence))
    def _case(self,d,cid):
        r=d.execute('SELECT * FROM cases WHERE id=?',(cid,)).fetchone()
        if not r: raise Denied('unknown case')
        return r
    def owner(self):
        with tx(self.db) as d: return tuple(d.execute('SELECT region,fence FROM authority').fetchone())
    def admit(self,cid,amount,approved,region,fence):
        if not cid or type(amount) is not int or amount<=0 or type(approved) is not bool: raise Denied('invalid contract')
        with tx(self.db) as d:
            self._auth(d,region,fence)
            row=d.execute('SELECT amount,approved FROM cases WHERE id=?',(cid,)).fetchone()
            if row:
                if tuple(row)!=(amount,int(approved)): raise Denied('conflicting replay')
                return
            d.execute("INSERT INTO cases VALUES (?,?,?,'accepted',1)",(cid,amount,int(approved)))
            self._audit(d,'accepted',cid,fence)
    def failover(self,old,new,fence):
        # trusted incident controller; health detection belongs to caller
        if new not in ('A','B') or new==old: raise Denied('bad target')
        with tx(self.db) as d:
            self._auth(d,old,fence)
            d.execute('UPDATE authority SET region=?,fence=?',(new,fence+1)); self._audit(d,'failover',None,fence+1)
        return fence+1
    def refund(self,cid,region,fence,fault=None):
        with tx(self.db) as d:
            self._auth(d,region,fence); r=self._case(d,cid)
            if not r['approved']: raise Denied('not approved')
            if r['phase']!='accepted':
                if d.execute('SELECT amount FROM ledger WHERE id=?',(cid,)).fetchone() is None: raise Denied('missing ledger')
                return
            if fault=='before_ledger': raise Crash(fault)
            d.execute('INSERT INTO ledger VALUES (?,?)',(cid,r['amount']))
            if fault=='after_ledger_before_commit': raise Crash(fault)
            d.execute("UPDATE cases SET phase='refunded',version=version+1 WHERE id=?",(cid,));self._audit(d,'refund',cid,fence)
        if fault=='after_refund_commit': raise Crash(fault)
    def prepare_letter(self,cid,region,fence):
        with tx(self.db) as d:
            self._auth(d,region,fence); r=self._case(d,cid)
            if r['phase']!='refunded': raise Denied('not a new letter intent')
            d.execute("UPDATE cases SET phase='unknown_letter',version=version+1 WHERE id=?",(cid,));self._audit(d,'send_intent',cid,fence)
            return r['amount']
    def send_letter(self,cid,region,fence,fault=None):
        amount=self.prepare_letter(cid,region,fence)
        if fault=='after_intent': raise Crash(fault)
        # No global atomicity across workflow and external sink. Recheck limits
        # the local window but cannot fence the external endpoint itself.
        with tx(self.db) as d: self._auth(d,region,fence)
        with tx(self.sink) as d:
            receipt=d.execute('INSERT INTO delivered(case_id,amount) VALUES (?,?)',(cid,amount)).lastrowid
        if fault=='after_letter_effect': raise Crash(fault)
        self.reconcile(cid,region,fence,receipt)
    def reconcile(self,cid,region,fence,receipt):
        # Synthetic receipt from a separate persistent service. No absence proof.
        with tx(self.sink) as s:
            records=s.execute('SELECT receipt,amount FROM delivered WHERE case_id=?',(cid,)).fetchall()
        with tx(self.db) as d:
            self._auth(d,region,fence); r=self._case(d,cid)
            if len(records)!=1 or tuple(records[0])!=(receipt,r['amount']): raise Denied('missing, conflicting or duplicate evidence')
            if r['phase']=='closed': return
            if r['phase']!='unknown_letter': raise Denied('no send intent')
            d.execute("UPDATE cases SET phase='closed',version=version+1 WHERE id=?",(cid,));self._audit(d,'reconciled',cid,fence)
    def snapshot(self,path):
        with sqlite3.connect(self.db) as src,sqlite3.connect(path) as dst: src.backup(dst)
    def summary(self,cid):
        with tx(self.db) as d:
            r=self._case(d,cid); led=d.execute('SELECT amount FROM ledger WHERE id=?',(cid,)).fetchall();audit=[x[0] for x in d.execute('SELECT kind FROM audit ORDER BY seq')]
        with tx(self.sink) as d: receipts=[tuple(x) for x in d.execute('SELECT receipt,amount FROM delivered WHERE case_id=?',(cid,))]
        return {'phase':r['phase'],'refund_count':len(led),'refund_minor_units':sum(x[0] for x in led),'letters':receipts,'audit':audit}


def burn(bad,total,target):
    if type(bad) is not int or type(total) is not int or not 0<=bad<=total or total<=0 or not 0<target<1: raise ValueError('invalid or absent SLI')
    return Fraction(bad,total)/(1-Fraction(str(target)))

def alert(windows,target=.999):
    # Missing telemetry is not green; this function assumes event-count windows.
    for key in ('1h','5m','6h','30m'):
        if key not in windows or windows[key][1]==0: return 'INSUFFICIENT_DATA'
    b={k:burn(*windows[k],target) for k in ('1h','5m','6h','30m')}
    if b['1h']>=Fraction('14.4') and b['5m']>=Fraction('14.4'): return 'PAGE_FAST'
    if b['6h']>=6 and b['30m']>=6: return 'PAGE_SLOW'
    return 'NO_PAGE'

def scenario(root,fault):
    r=Recovery(root); r.admit('case-1',3500,True,'A',1); start=time.monotonic_ns()
    try:
        r.refund('case-1','A',1,fault);r.send_letter('case-1','A',1,fault)
    except Crash: pass
    else: raise AssertionError('injection did not fire')
    detected=time.monotonic_ns(); before=r.summary('case-1'); f=r.failover('A','B',1)
    # Actual reconnection to persisted databases, no in-memory state reused.
    r=Recovery(root)
    try:r.refund('case-1','A',1)
    except Denied: stale=True
    else: stale=False
    if before['phase']=='accepted': r.refund('case-1','B',f)
    if r.summary('case-1')['phase']=='refunded': r.send_letter('case-1','B',f)
    elif before['phase']=='unknown_letter' and before['letters']: r.reconcile('case-1','B',f,before['letters'][0][0])
    after=r.summary('case-1'); service=time.monotonic_ns()
    # Do not permit new sends for unresolved intent on failback either.
    r.failover('B','A',f); final=r.summary('case-1')
    return {'fault':fault,'before':before,'after':after,'final':final,'stale_refused':stale,'owner':r.owner(), 'local_detection_to_disposition_ms':round((service-detected)/1e6,3),'local_admission_to_detection_ms':round((detected-start)/1e6,3)}

FAULTS=('before_ledger','after_ledger_before_commit','after_refund_commit','after_intent','after_letter_effect')

def experiment():
    with tempfile.TemporaryDirectory() as t:
        root=Path(t); cases=[scenario(root/fault,fault) for fault in FAULTS]
        b=Recovery(root/'backup'); b.admit('c1',3500,True,'A',1); backup=root/'snapshot.db';b.snapshot(backup);b.admit('c2',1000,True,'A',1)
        with sqlite3.connect(backup) as d: restored=d.execute('SELECT id FROM cases ORDER BY id').fetchall(); integrity=d.execute('PRAGMA integrity_check').fetchone()[0]
        with sqlite3.connect(b.db) as d: primary=d.execute('SELECT id FROM cases ORDER BY id').fetchall()
        return {'classification':'EXECUTED-LOCAL synthetic logical-region experiment, not cloud failover','cases':cases,'backup':{'restored':restored,'primary':primary,'integrity':integrity,'missing_acknowledged_ids':sorted(set(x[0] for x in primary)-set(x[0] for x in restored))},'burn':{k:alert(v) for k,v in {'fast':{'1h':(20,1000),'5m':(3,100),'6h':(20,6000),'30m':(3,500)},'slow':{'1h':(6,1000),'5m':(1,100),'6h':(42,6000),'30m':(4,500)},'missing':{}}.items()}}
if __name__=='__main__': print(json.dumps(experiment(),indent=2))
