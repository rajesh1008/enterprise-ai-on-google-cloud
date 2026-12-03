"""Local separate-store restore and fenced sink exercise; not a distributed consensus protocol."""
from pathlib import Path
import sqlite3, hashlib, json, os, sys, subprocess, tempfile, time
from concurrent.futures import ThreadPoolExecutor
from threading import Event
from .recovery import tx, Denied


def digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':')).encode()).hexdigest()

class Journal:
    def __init__(self,path):
        self.path=Path(path)
        with tx(self.path) as d:
            d.execute('CREATE TABLE IF NOT EXISTS events(seq INTEGER PRIMARY KEY, case_id TEXT UNIQUE, amount INTEGER, logical_ms INTEGER, prev TEXT, hash TEXT)')
    def rows(self):
        with tx(self.path) as d: return [tuple(r) for r in d.execute('SELECT * FROM events ORDER BY seq')]
    def append(self,cid,amount,ms):
        if not cid or type(amount) is not int or amount<=0 or type(ms) is not int: raise Denied('invalid event')
        with tx(self.path) as d:
            old=d.execute('SELECT * FROM events WHERE case_id=?',(cid,)).fetchone()
            if old:
                if tuple(old)[2:4]!=(amount,ms):raise Denied('conflicting replay')
                return tuple(old)
            last=d.execute('SELECT seq,logical_ms,hash FROM events ORDER BY seq DESC LIMIT 1').fetchone()
            if last and ms<last[1]: raise Denied('clock moved backwards')
            core=(last[0]+1 if last else 1,cid,amount,ms,last[2] if last else 'GENESIS')
            row=core+(digest(core),);d.execute('INSERT INTO events VALUES(?,?,?,?,?,?)',row);return row
    def apply(self,rows):
        validate(rows)
        with tx(self.path) as d:
            local=[tuple(r) for r in d.execute('SELECT * FROM events ORDER BY seq')];validate(local)
            if rows[:len(local)]!=local:raise Denied('divergent or regressing prefix')
            d.executemany('INSERT INTO events VALUES(?,?,?,?,?,?)',rows[len(local):])

def validate(rows):
    prev='GENESIS'; seen=set(); last_ms=-1
    for i,row in enumerate(rows,1):
        seq,cid,amount,ms,p,h=row
        if seq!=i or cid in seen or amount<=0 or ms<last_ms or p!=prev or h!=digest(row[:-1]):raise Denied('invalid journal chain')
        seen.add(cid);prev=h;last_ms=ms

def assessment(restored,ack,incident_ms):
    validate(restored);validate(ack)
    # The witness is a trusted manifest of actual acknowledgements in this lab.
    if restored[:len(ack)]!=ack[:len(restored)]:raise Denied('ack divergence')
    if ack and incident_ms<ack[-1][3]:raise Denied('invalid incident time')
    missing=ack[len(restored):]; common=min(len(restored),len(ack))
    return {'ack_watermark':len(ack),'restored_watermark':len(restored),'missing_acknowledged_ids':[r[1] for r in missing], 'missing_minor_units':sum(r[2] for r in missing), 'recovered_ack_watermark':common,'incident_to_last_recovered_logical_ms':incident_ms-ack[common-1][3] if common else None,'missing_ack_span_logical_ms':ack[-1][3]-ack[common-1][3] if missing and common else None,'unacknowledged_restored_ids':[r[1] for r in restored[len(ack):]],'accept':not missing and len(restored)==len(ack)}

class Sink:
    """Trusted controller installs new generation at sink BEFORE publishing new owner.
    A local DB serialises fence and effect; caller identities are fixture strings."""
    def __init__(self,path):
        self.path=Path(path)
        with tx(self.path) as d:
            d.execute('CREATE TABLE IF NOT EXISTS authority(id INTEGER PRIMARY KEY CHECK(id=1),owner TEXT,fence INTEGER)');d.execute("INSERT OR IGNORE INTO authority VALUES(1,'A',1)")
            d.execute('CREATE TABLE IF NOT EXISTS effects(id TEXT PRIMARY KEY, amount INTEGER, fence INTEGER)')
    def promote(self,old,new,fence):
        if new not in ('A','B') or old==new:raise Denied('bad target')
        with tx(self.path) as d:
            if tuple(d.execute('SELECT owner,fence FROM authority').fetchone())!=(old,fence):raise Denied('stale promotion')
            d.execute('UPDATE authority SET owner=?,fence=?',(new,fence+1))
        return fence+1
    def effect(self,owner,fence,cid,amount):
        if not cid or type(amount) is not int or amount<=0:raise Denied('bad effect')
        with tx(self.path) as d:
            if tuple(d.execute('SELECT owner,fence FROM authority').fetchone())!=(owner,fence):raise Denied('stale sink fence')
            old=d.execute('SELECT amount,fence FROM effects WHERE id=?',(cid,)).fetchone()
            if old:
                if old[0]!=amount:raise Denied('conflicting effect')
                return tuple(old)
            d.execute('INSERT INTO effects VALUES(?,?,?)',(cid,amount,fence));return (amount,fence)
    def rows(self):
        with tx(self.path) as d:return [tuple(r) for r in d.execute('SELECT * FROM effects ORDER BY id')]

def stale_race(path):
    s=Sink(path);ready=Event();resume=Event()
    def old_worker():
        ready.set()
        if not resume.wait(5):raise RuntimeError('barrier timeout')
        try:s.effect('A',1,'case-1',3500)
        except Denied:return 'DENIED'
        return 'UNEXPECTED_EFFECT'
    with ThreadPoolExecutor(max_workers=1) as pool:
        f=pool.submit(old_worker)
        if not ready.wait(5):raise RuntimeError('barrier timeout')
        e=s.promote('A','B',1);new=s.effect('B',e,'case-1',3500);resume.set();old=f.result(5)
    e=s.promote('B','A',e); replay=s.effect('A',e,'case-1',3500)
    return {'old_worker':old,'new_receipt':new,'failback_epoch':e,'replay_receipt':replay,'effects':s.rows()}

def interrupted_transaction(path):
    # Parent waits until the child has executed two SQL writes in an OPEN transaction,
    # then kills it while it is blocked. No Python exception unwinds that transaction.
    with tx(path) as d:d.execute('CREATE TABLE IF NOT EXISTS effects(id INTEGER PRIMARY KEY, amount INTEGER)');d.execute('CREATE TABLE IF NOT EXISTS states(id INTEGER PRIMARY KEY, phase TEXT)')
    code="import sqlite3,sys,time; d=sqlite3.connect(sys.argv[1]); d.execute('BEGIN IMMEDIATE'); d.execute('INSERT INTO effects VALUES(1,3500)'); d.execute(\"INSERT INTO states VALUES(1,'paid')\"); print('OPEN',flush=True); time.sleep(60); d.commit()"
    p=subprocess.Popen([sys.executable,'-c',code,str(path)],stdout=subprocess.PIPE,text=True)
    import select
    try:
        if not select.select([p.stdout],[],[],5)[0] or p.stdout.readline().strip()!='OPEN':raise RuntimeError('child failed to reach barrier')
        start=time.monotonic_ns();p.kill();rc=p.wait(timeout=5)
    finally:
        if p.poll() is None:p.kill();p.wait()
        p.stdout.close()
    with tx(path) as d:
        before=[d.execute('SELECT count(*) FROM '+n).fetchone()[0] for n in ('effects','states')]; integrity=d.execute('PRAGMA integrity_check').fetchone()[0]
        d.execute('INSERT INTO effects VALUES(1,3500)');d.execute("INSERT INTO states VALUES(1,'paid')")
    with tx(path) as d:after=[d.execute('SELECT count(*) FROM '+n).fetchone()[0] for n in ('effects','states')]
    return {'exit':rc,'after_kill_counts':before,'integrity':integrity,'after_recovery_counts':after,'local_kill_to_recovery_ms':round((time.monotonic_ns()-start)/1e6,3)}

def restore_fixture(root):
    root=Path(root);a=Journal(root/'primary.db');b=Journal(root/'replica.db');w=Journal(root/'ack.db')
    for i,ms in enumerate((1000,2000,3000),1):
        row=a.append(f'case-{i}',3500,ms);w.apply(a.rows())
        if i==2:b.apply(a.rows())
    # Actual backup into separate DB file. Recover using only backup + witness.
    with sqlite3.connect(b.path) as src,sqlite3.connect(root/'backup.db') as dst:src.backup(dst)
    restored=Journal(root/'backup.db');a.path.rename(root/'primary.offline')
    initial=assessment(restored.rows(),w.rows(),3500)
    # In this lab witness stores full trusted event payloads; real ACK receipts may not.
    restored.apply(w.rows());complete=assessment(restored.rows(),w.rows(),3500)
    restored.append('case-4',3500,4000);w.apply(restored.rows());b.apply(restored.rows())
    # Never restore old primary over new work. Rebuild it from the reconciled prefix.
    original=Journal(root/'primary.offline');original.apply(restored.rows())
    return {'initial':initial,'reconciled':complete,'failback':assessment(original.rows(),w.rows(),4100),'replica_matches':b.rows()==original.rows(),'total_minor_units':sum(r[2] for r in original.rows())}
