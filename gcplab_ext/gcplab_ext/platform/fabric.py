"""Local synthetic multi-department admission and accounting lab.
Trusted in-process fixture identity only. No external model/tool/agent dispatch.
SQLite serialises writers on one database; this is not a distributed control plane.
All prices are hypothetical integer micro-GBP, one synthetic accounting window.
"""
from contextlib import contextmanager
from dataclasses import dataclass, asdict
from hashlib import sha256
import json
import sqlite3

DEPARTMENTS = ('retail', 'commercial', 'finance', 'risk', 'service', 'engineering')
KINDS = ('model', 'mcp', 'a2a')

class Denied(Exception):
    pass

def canon(x):
    return json.dumps(x, sort_keys=True, separators=(',', ':'))

def digest(x):
    return sha256(canon(x).encode()).hexdigest()

@dataclass(frozen=True)
class Principal:
    """Produced by a trusted identity adapter, never deserialised from user JSON."""
    subject: str
    expires: int

@dataclass(frozen=True)
class Request:
    request_id: str
    tenant: str
    agent: str
    version: str
    kind: str
    capability: str
    contract: str
    resource: str
    purpose: str
    max_units: int

class Fabric:
    def __init__(self, path):
        self.path = str(path)
        with self.tx() as c:
            c.executescript('''
            CREATE TABLE IF NOT EXISTS tenants(id TEXT PRIMARY KEY, status TEXT NOT NULL,
              rev INTEGER NOT NULL, budget INTEGER NOT NULL, quota INTEGER NOT NULL);
            CREATE TABLE IF NOT EXISTS principals(subject TEXT PRIMARY KEY, tenant TEXT NOT NULL,
              agent TEXT NOT NULL, enabled INTEGER NOT NULL);
            CREATE TABLE IF NOT EXISTS releases(tenant TEXT, agent TEXT, version TEXT, owner TEXT,
              purpose TEXT, evaluation TEXT, status TEXT, manifest TEXT,
              PRIMARY KEY(tenant,agent,version));
            CREATE TABLE IF NOT EXISTS routes(tenant TEXT, kind TEXT, capability TEXT, contract TEXT,
              route TEXT, unit_price INTEGER, approved INTEGER,
              PRIMARY KEY(tenant,kind,capability,contract,route));
            CREATE TABLE IF NOT EXISTS assets(tenant TEXT, kind TEXT, id TEXT, purpose TEXT, value TEXT,
              PRIMARY KEY(tenant,kind,id));
            CREATE TABLE IF NOT EXISTS jobs(seq INTEGER PRIMARY KEY AUTOINCREMENT,
              tenant TEXT, request_id TEXT, subject TEXT, fingerprint TEXT, request TEXT,
              route TEXT, price INTEGER, reservation INTEGER, actual INTEGER, rev INTEGER,
              expires INTEGER, state TEXT, output_digest TEXT, UNIQUE(tenant,request_id));
            CREATE TABLE IF NOT EXISTS cursor(id INTEGER PRIMARY KEY CHECK(id=1), last TEXT);
            INSERT OR IGNORE INTO cursor VALUES(1,'');
            CREATE TABLE IF NOT EXISTS audit(seq INTEGER PRIMARY KEY AUTOINCREMENT,
              tenant TEXT, event TEXT, request_id TEXT, detail TEXT);
            ''')
    @contextmanager
    def tx(self):
        c = sqlite3.connect(self.path, timeout=10, isolation_level=None)
        c.row_factory = sqlite3.Row
        try:
            c.execute('BEGIN IMMEDIATE')
            yield c
            c.commit()
        except BaseException:
            c.rollback()
            raise
        finally:
            c.close()
    @staticmethod
    def _one(c, sql, args=()):
        return c.execute(sql, args).fetchone()
    @staticmethod
    def _audit(c, tenant, event, request_id='', detail=None):
        c.execute('INSERT INTO audit(tenant,event,request_id,detail) VALUES(?,?,?,?)',
                  (tenant,event,request_id,canon(detail or {})))
    def onboard(self, tenant, budget, quota, owner):
        if not tenant or not owner or type(budget) is not int or type(quota) is not int or min(budget,quota)<=0:
            raise Denied('invalid tenant contract')
        with self.tx() as c:
            if self._one(c,'SELECT id FROM tenants WHERE id=?',(tenant,)):
                raise Denied('tenant identifier is never recycled')
            c.execute('INSERT INTO tenants VALUES(?,?,?,?,?)',(tenant,'staged',1,budget,quota))
            self._audit(c,tenant,'onboard',detail={'owner':owner})
    def register(self, tenant, agent, version, owner, purpose, evaluation, manifest):
        # trusted control plane; evidence is a fixture, not a signature or actual eval
        if not all((agent,version,owner,purpose,evaluation,manifest)) or evaluation != 'fixture-pass':
            raise Denied('release evidence missing or not passed')
        with self.tx() as c:
            t=self._one(c,'SELECT * FROM tenants WHERE id=?',(tenant,))
            if not t or t['status'] not in ('staged','active'):
                raise Denied('tenant not provisionable')
            if self._one(c,'SELECT 1 FROM releases WHERE tenant=? AND agent=? AND version=?',(tenant,agent,version)):
                raise Denied('release version immutable')
            c.execute('INSERT INTO releases VALUES(?,?,?,?,?,?,?,?)',
                      (tenant,agent,version,owner,purpose,evaluation,'approved',digest(manifest)))
            self._audit(c,tenant,'register',detail={'agent':agent,'version':version,'manifest':digest(manifest)})
    def bind(self, tenant, subject, agent):
        with self.tx() as c:
            if not self._one(c,'SELECT 1 FROM releases WHERE tenant=? AND agent=? AND status=?',(tenant,agent,'approved')):
                raise Denied('unknown agent')
            if self._one(c,'SELECT 1 FROM principals WHERE subject=?',(subject,)):
                raise Denied('principal cannot be reassigned')
            c.execute('INSERT INTO principals VALUES(?,?,?,1)',(subject,tenant,agent))
    def route(self, tenant, kind, cap, contract, route, price):
        if kind not in KINDS or not cap or not contract or not route or type(price) is not int or not 0<price<=10**6:
            raise Denied('invalid route')
        with self.tx() as c:
            t=self._one(c,'SELECT * FROM tenants WHERE id=?',(tenant,))
            if not t or t['status'] not in ('staged','active'):
                raise Denied('tenant not provisionable')
            if self._one(c,'SELECT 1 FROM routes WHERE tenant=? AND kind=? AND capability=? AND contract=? AND route=?',(tenant,kind,cap,contract,route)):
                raise Denied('route version immutable')
            c.execute('INSERT INTO routes VALUES(?,?,?,?,?,?,1)',(tenant,kind,cap,contract,route,price))
            # Policy revisions invalidate pending deliveries. A staged tenant has no pending jobs.
            c.execute('UPDATE tenants SET rev=rev+1 WHERE id=?',(tenant,))
            self._audit(c,tenant,'route-approved',detail={'kind':kind,'route':route})
    def put_asset(self, tenant, kind, resource, purpose, value):
        if kind not in ('data','memory','retrieval'):
            raise Denied('invalid store')
        with self.tx() as c:
            if not self._one(c,'SELECT 1 FROM tenants WHERE id=? AND status IN (\'staged\',\'active\')',(tenant,)):
                raise Denied('tenant not provisionable')
            c.execute('INSERT INTO assets VALUES(?,?,?,?,?)',(tenant,kind,resource,purpose,value))
    def activate(self, tenant):
        with self.tx() as c:
            t=self._one(c,'SELECT * FROM tenants WHERE id=?',(tenant,))
            if not t or t['status']!='staged': raise Denied('not staged')
            for sql in ('SELECT 1 FROM principals WHERE tenant=? AND enabled=1',
                        'SELECT 1 FROM releases WHERE tenant=? AND status=\'approved\'',
                        'SELECT 1 FROM routes WHERE tenant=? AND approved=1'):
                if not self._one(c,sql,(tenant,)): raise Denied('incomplete onboarding')
            c.execute('UPDATE tenants SET status=\'active\',rev=rev+1 WHERE id=?',(tenant,))
            self._audit(c,tenant,'activate')
    def _identity(self,c,p,tenant,now):
        if not isinstance(p,Principal) or type(now) is not int or now>=p.expires:
            raise Denied('invalid or expired principal')
        b=self._one(c,'SELECT * FROM principals WHERE subject=? AND enabled=1',(p.subject,))
        if not b or b['tenant']!=tenant: raise Denied('tenant mismatch')
        t=self._one(c,'SELECT * FROM tenants WHERE id=?',(tenant,))
        if not t or t['status']!='active': raise Denied('tenant inactive')
        return b,t
    def _policy(self,c,p,r,now):
        b,t=self._identity(c,p,r.tenant,now)
        if b['agent']!=r.agent: raise Denied('agent mismatch')
        rel=self._one(c,'SELECT * FROM releases WHERE tenant=? AND agent=? AND version=? AND status=\'approved\'',(r.tenant,r.agent,r.version))
        if not rel or rel['purpose']!=r.purpose: raise Denied('release or purpose not approved')
        if r.kind not in KINDS or type(r.max_units) is not int or not 0<r.max_units<=1000 or not r.request_id:
            raise Denied('invalid request bounds')
        # Synthetic resource scope: data, memory and retrieval must each be tenant/purpose scoped.
        for store in ('data','memory','retrieval'):
            if not self._one(c,'SELECT 1 FROM assets WHERE tenant=? AND kind=? AND id=? AND purpose=?',(r.tenant,store,r.resource,r.purpose)):
                raise Denied('resource outside authorised scope')
        return t
    def _totals(self,c,tenant):
        row=self._one(c,"""SELECT COALESCE(SUM(actual),0) spent,
         COALESCE(SUM(CASE WHEN state IN ('queued','running','unknown') THEN reservation ELSE 0 END),0) reserved,
         COALESCE(SUM(CASE WHEN state IN ('queued','running','unknown') THEN 1 ELSE 0 END),0) outstanding
         FROM jobs WHERE tenant=?""",(tenant,))
        return dict(row)
    def admit(self,p,r,now):
        with self.tx() as c:
            t=self._policy(c,p,r,now)
            fp=digest({'subject':p.subject,'request':asdict(r)})
            prior=self._one(c,'SELECT * FROM jobs WHERE tenant=? AND request_id=?',(r.tenant,r.request_id))
            if prior:
                if prior['fingerprint']!=fp: raise Denied('idempotency conflict')
                if prior['rev']!=t['rev'] or now>=prior['expires'] or prior['state']=='cancelled': raise Denied('stale retry')
                return dict(prior)
            route=self._one(c,'SELECT * FROM routes WHERE tenant=? AND kind=? AND capability=? AND contract=? AND approved=1 ORDER BY unit_price,route LIMIT 1', (r.tenant,r.kind,r.capability,r.contract))
            if not route: raise Denied('no approved compatible route')
            totals=self._totals(c,r.tenant); reserve=r.max_units*route['unit_price']
            if totals['outstanding']>=t['quota']: raise Denied('outstanding quota exhausted')
            if totals['spent']+totals['reserved']+reserve>t['budget']: raise Denied('budget exhausted')
            c.execute('''INSERT INTO jobs(tenant,request_id,subject,fingerprint,request,route,price,reservation,rev,expires,state)
                         VALUES(?,?,?,?,?,?,?,?,?,?,?)''',(r.tenant,r.request_id,p.subject,fp,canon(asdict(r)),route['route'],route['unit_price'],reserve,t['rev'],p.expires,'queued'))
            self._audit(c,r.tenant,'admit',r.request_id,{'reservation':reserve,'rev':t['rev'],'route':route['route']})
            return dict(self._one(c,'SELECT * FROM jobs WHERE tenant=? AND request_id=?',(r.tenant,r.request_id)))
    def _check_current(self,c,job,now):
        r=Request(**json.loads(job['request'])); p=Principal(job['subject'],job['expires'])
        t=self._policy(c,p,r,now)
        if t['rev']!=job['rev']: raise Denied('policy changed since admission')
        if not self._one(c,'SELECT 1 FROM routes WHERE tenant=? AND kind=? AND capability=? AND contract=? AND route=? AND approved=1',(r.tenant,r.kind,r.capability,r.contract,job['route'])):
            raise Denied('route withdrawn')
    def dispatch(self,now):
        """Trusted worker loop, one job per active tenant in lexical round robin."""
        with self.tx() as c:
            while True:
                ids=[r[0] for r in c.execute("SELECT DISTINCT tenant FROM jobs WHERE state='queued' ORDER BY tenant")]
                if not ids:return None
                last=self._one(c,'SELECT last FROM cursor WHERE id=1')[0]
                tenant=next((i for i in ids if i>last),ids[0])
                j=self._one(c,"SELECT * FROM jobs WHERE tenant=? AND state='queued' ORDER BY seq LIMIT 1",(tenant,))
                c.execute('UPDATE cursor SET last=? WHERE id=1',(tenant,))
                try:self._check_current(c,j,now)
                except Denied:
                    c.execute("UPDATE jobs SET state='cancelled' WHERE seq=?",(j['seq'],));self._audit(c,tenant,'cancel-before-dispatch',j['request_id']);continue
                c.execute("UPDATE jobs SET state='running' WHERE seq=?",(j['seq'],));self._audit(c,tenant,'dispatch',j['request_id'])
                return dict(self._one(c,'SELECT * FROM jobs WHERE seq=?',(j['seq'],)))
    def mark_unknown(self,tenant,request_id):
        with self.tx() as c:
            j=self._one(c,'SELECT * FROM jobs WHERE tenant=? AND request_id=?',(tenant,request_id))
            if not j or j['state']!='running':raise Denied('not running')
            c.execute("UPDATE jobs SET state='unknown' WHERE seq=?",(j['seq'],));self._audit(c,tenant,'outcome-unknown',request_id)
    def settle(self,tenant,request_id,actual_units,result):
        """Trusted metering/reconciliation boundary. No external effect executed here."""
        if type(actual_units) is not int or not 0<=actual_units<=10**9: raise Denied('invalid metering')
        with self.tx() as c:
            j=self._one(c,'SELECT * FROM jobs WHERE tenant=? AND request_id=?',(tenant,request_id))
            if not j:raise Denied('unknown job')
            amount=actual_units*j['price']; out=digest(result)
            if j['state'] in ('settled','overrun'):
                if j['actual']!=amount or j['output_digest']!=out:raise Denied('settlement conflict')
                return j['actual']
            if j['state'] not in ('running','unknown'):raise Denied('not dispatched')
            state='overrun' if amount>j['reservation'] else 'settled'
            c.execute('UPDATE jobs SET state=?,actual=?,output_digest=? WHERE seq=?',(state,amount,out,j['seq']))
            if state=='overrun':c.execute("UPDATE tenants SET status=CASE WHEN status='retired' THEN status ELSE 'suspended' END,rev=rev+1 WHERE id=?",(tenant,))
            self._audit(c,tenant,state,request_id,{'actual':amount,'reserved':j['reservation'],'digest':out})
            return amount
    def deliver(self,p,tenant,request_id,result,now):
        with self.tx() as c:
            self._identity(c,p,tenant,now)
            j=self._one(c,'SELECT * FROM jobs WHERE tenant=? AND request_id=?',(tenant,request_id))
            if not j or j['subject']!=p.subject or j['state']!='settled' or digest(result)!=j['output_digest']:
                raise Denied('invalid delivery')
            self._check_current(c,j,now)
            self._audit(c,tenant,'deliver',request_id,{'digest':j['output_digest']})
            return result
    def read(self,p,tenant,agent,version,store,resource,purpose,now):
        with self.tx() as c:
            b,_=self._identity(c,p,tenant,now)
            rel=self._one(c,'SELECT 1 FROM releases WHERE tenant=? AND agent=? AND version=? AND purpose=? AND status=\'approved\'',(tenant,agent,version,purpose))
            if b['agent']!=agent or not rel:raise Denied('invalid release')
            a=self._one(c,'SELECT value FROM assets WHERE tenant=? AND kind=? AND id=? AND purpose=?',(tenant,store,resource,purpose))
            if not a:raise Denied('resource outside authorised scope')
            return a[0]
    def withdraw_route(self,tenant,route):
        with self.tx() as c:
            c.execute("UPDATE routes SET approved=0 WHERE tenant=? AND route=?",(tenant,route))
            c.execute('UPDATE tenants SET rev=rev+1 WHERE id=?',(tenant,))
            self._audit(c,tenant,'withdraw-route',detail={'route':route})
    def attempt(self,p,r,now):
        """Gateway-facing admission wrapper. Denial evidence is separately committed.
        Never assign a spoofed tenant to the victim's audit stream.
        """
        try: return self.admit(p,r,now)
        except Denied as exc:
            with self.tx() as c:
                b=self._one(c,'SELECT tenant FROM principals WHERE subject=?',(p.subject,)) if isinstance(p,Principal) else None
                self._audit(c,b['tenant'] if b else '_unattributed','deny',detail={'reason':str(exc),'request_digest':digest(asdict(r))})
            raise
    def revoke_release(self,tenant,agent,version):
        with self.tx() as c:
            c.execute("UPDATE releases SET status='revoked' WHERE tenant=? AND agent=? AND version=?",(tenant,agent,version))
            c.execute('UPDATE tenants SET rev=rev+1 WHERE id=?',(tenant,));self._audit(c,tenant,'revoke-release')
    def offboard(self,tenant):
        """Disable new/queued/release traffic; retain unsettled charges and evidence."""
        with self.tx() as c:
            c.execute("UPDATE tenants SET status='retired',rev=rev+1 WHERE id=?",(tenant,))
            c.execute('UPDATE principals SET enabled=0 WHERE tenant=?',(tenant,))
            c.execute("UPDATE releases SET status='revoked' WHERE tenant=?",(tenant,))
            c.execute("UPDATE jobs SET state='cancelled' WHERE tenant=? AND state='queued'",(tenant,))
            self._audit(c,tenant,'retire',detail={'deletion':'separate retention workflow required'})
    def accounting(self,tenant):
        with self.tx() as c:
            return self._totals(c,tenant)
    def records(self,tenant):
        with self.tx() as c:
            return [dict(r) for r in c.execute('SELECT * FROM audit WHERE tenant=? ORDER BY seq',(tenant,))]

def fixture(path):
    f=Fabric(path)
    for tenant in DEPARTMENTS:
        f.onboard(tenant,100,3,tenant+'-owner')
        f.register(tenant,tenant+'-agent','v1',tenant+'-owner','service','fixture-pass',{'schema':'1','tenant':tenant})
        f.bind(tenant,tenant+'-principal',tenant+'-agent')
        for kind,cap in zip(KINDS,('reason','read-case','review')):
            f.route(tenant,kind,cap,'v1',tenant+'-'+kind+'-primary',2)
        f.route(tenant,'model','reason','v1',tenant+'-model-backup',3)
        for store in ('data','memory','retrieval'):
            f.put_asset(tenant,store,'same-case','service',tenant+'-'+store)
        f.activate(tenant)
    return f

def principal(tenant,expires=100):return Principal(tenant+'-principal',expires)
def request(tenant,rid='r1',**kw):
    args=dict(request_id=rid,tenant=tenant,agent=tenant+'-agent',version='v1',kind='model',capability='reason',contract='v1',resource='same-case',purpose='service',max_units=10)
    args.update(kw);return Request(**args)
