"""Persistent local bounded queue and breaker; no external dispatch guarantee."""
from .recovery import tx, Denied
from pathlib import Path

class DurableQueue:
    def __init__(self,path,capacity=12,per_tenant=4,slots=2,threshold=2,cooldown=10):
        self.path=Path(path); self.config=(capacity,per_tenant,slots,threshold,cooldown)
        if any(type(x) is not int or x<1 for x in self.config):raise ValueError('invalid config')
        with tx(self.path) as d:
            d.execute('CREATE TABLE IF NOT EXISTS config(id INTEGER PRIMARY KEY,c INTEGER,t INTEGER,s INTEGER,f INTEGER,h INTEGER)');d.execute('INSERT OR IGNORE INTO config VALUES(1,?,?,?,?,?)',self.config)
            if tuple(d.execute('SELECT c,t,s,f,h FROM config').fetchone())!=self.config:raise Denied('config mismatch')
            d.execute('CREATE TABLE IF NOT EXISTS jobs(seq INTEGER PRIMARY KEY, id TEXT UNIQUE, tenant TEXT, dep TEXT, deadline INTEGER, state TEXT, fence INTEGER DEFAULT 0)')
            d.execute('CREATE TABLE IF NOT EXISTS breakers(dep TEXT PRIMARY KEY,failures INTEGER,until_ms INTEGER,probe TEXT)')
    def admit(self,key,tenant,dep,deadline,now):
        c,t,*_=self.config
        if not key or not tenant or not dep or type(deadline) is not int or deadline<=now:return 'INVALID_OR_EXPIRED'
        with tx(self.path) as d:
            old=d.execute('SELECT tenant,dep,deadline FROM jobs WHERE id=?',(key,)).fetchone()
            if old:return 'REPLAY' if tuple(old)==(tenant,dep,deadline) else 'CONFLICT'
            live="state IN ('queued','running','unknown')"
            if d.execute(f'SELECT count(*) FROM jobs WHERE {live}').fetchone()[0]>=c:return 'FULL'
            if d.execute(f'SELECT count(*) FROM jobs WHERE {live} AND tenant=?',(tenant,)).fetchone()[0]>=t:return 'TENANT_FULL'
            d.execute("INSERT INTO jobs(id,tenant,dep,deadline,state) VALUES(?,?,?,?,'queued')",(key,tenant,dep,deadline));return 'QUEUED'
    def claim(self,now):
        _,_,slots,threshold,_=self.config
        with tx(self.path) as d:
            d.execute("UPDATE jobs SET state='expired' WHERE state='queued' AND deadline<=?",(now,))
            for r in d.execute("SELECT * FROM jobs WHERE state='queued' ORDER BY seq").fetchall():
                dep=r['dep'];b=d.execute('SELECT * FROM breakers WHERE dep=?',(dep,)).fetchone()
                if b and b['failures']>=threshold and (now<b['until_ms'] or b['probe']):continue
                # Limit each dependency, including unknown slots: isolation at the expense of availability.
                if d.execute("SELECT count(*) FROM jobs WHERE dep=? AND state IN ('running','unknown')",(dep,)).fetchone()[0]>=slots:continue
                if b and b['failures']>=threshold:d.execute('UPDATE breakers SET probe=? WHERE dep=?',(r['id'],dep))
                d.execute("UPDATE jobs SET state='running',fence=fence+1 WHERE id=?",(r['id'],));return (r['id'],r['fence']+1)
            return None
    def finish(self,key,fence,outcome,now):
        _,_,_,threshold,cooldown=self.config
        if outcome not in ('ok','definite_failure','unknown'):raise Denied('invalid outcome')
        with tx(self.path) as d:
            r=d.execute('SELECT * FROM jobs WHERE id=?',(key,)).fetchone()
            if not r or r['state']!='running' or r['fence']!=fence:raise Denied('stale completion')
            dep=r['dep'];b=d.execute('SELECT * FROM breakers WHERE dep=?',(dep,)).fetchone();failures=b['failures'] if b else 0
            if outcome=='unknown':
                d.execute("UPDATE jobs SET state='unknown' WHERE id=?",(key,));failures+=1
            else:
                d.execute('UPDATE jobs SET state=? WHERE id=?',('done' if outcome=='ok' else 'failed',key));failures=0 if outcome=='ok' else failures+1
            # Never clear a probe with an unrelated successful completion while open.
            probe=b['probe'] if b else None
            if b and b['failures']>=threshold and probe!=key and outcome=='ok':failures=b['failures']
            if probe==key:probe=None
            until=max(b['until_ms'] if b else 0,now+cooldown) if failures>=threshold and outcome!='ok' else (b['until_ms'] if b and failures>=threshold else 0)
            d.execute('INSERT OR REPLACE INTO breakers VALUES(?,?,?,?)',(dep,failures,until,probe))
    def quarantine_after_restart(self):
        # Requires externally fenced/paused workers. No automatic redispatch.
        with tx(self.path) as d:
            n=d.execute("UPDATE jobs SET state='unknown' WHERE state='running'").rowcount;d.execute('UPDATE breakers SET probe=NULL');return n
    def counts(self):
        with tx(self.path) as d:return dict(d.execute('SELECT state,count(*) FROM jobs GROUP BY state').fetchall())
