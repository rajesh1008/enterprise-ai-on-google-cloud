"""C229 bounded local successor to fabric.py. No live provider or IAM calls.
SQLite is the trusted authority for this exercise; Ed25519 signatures protect
canonical fixture documents, not production identities or evaluation outcomes.
"""
from contextlib import contextmanager
from dataclasses import dataclass, asdict
from hashlib import sha256
from collections import deque
import json
import sqlite3
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.exceptions import InvalidSignature
from .fabric import Denied, canon, digest, DEPARTMENTS


def require(condition, message):
    if not condition:
        raise Denied(message)


def signed(key, domain, payload):
    return {'payload': payload, 'signature': key.sign((domain+'\n'+canon(payload)).encode()).hex()}


def verified(key, domain, envelope):
    try:
        require(set(envelope)=={'payload','signature'}, 'invalid envelope')
        payload=envelope['payload']
        key.verify(bytes.fromhex(envelope['signature']), (domain+'\n'+canon(payload)).encode())
        return payload
    except (InvalidSignature, ValueError, TypeError, KeyError, AttributeError):
        raise Denied('invalid signature') from None


@dataclass(frozen=True)
class Route:
    kind: str
    version: str
    endpoint: str
    audience: str
    operation: str
    price: int


ROUTES = {
    'model': Route('model','halcyon-model/1','local:model','model-cell','generate',2),
    'mcp': Route('mcp','2025-11-25','local:mcp','tool-cell','read-case',3),
    'a2a': Route('a2a','0.3.0','local:a2a','review-cell','review',4),
}


@dataclass(frozen=True)
class Call:
    id: str
    tenant: str
    agent: str
    release: str
    actor: str
    subject: str
    purpose: str
    resource: str
    route: str
    version: str
    operation: str
    audience: str
    units: int
    period: str


class Assurance:
    def __init__(self,path,release_key,grant_key,meter_key):
        self.path=str(path)
        self.release_key=release_key; self.grant_key=grant_key; self.meter_key=meter_key
        with self.tx() as c:
            c.executescript('''
            CREATE TABLE IF NOT EXISTS tenant(id TEXT PRIMARY KEY, state TEXT, epoch INTEGER,
              outstanding INTEGER, units INTEGER, route_limit INTEGER, weight INTEGER);
            CREATE TABLE IF NOT EXISTS period(tenant TEXT, period TEXT, budget INTEGER, state TEXT,
              PRIMARY KEY(tenant,period));
            CREATE TABLE IF NOT EXISTS release(tenant TEXT, agent TEXT, version TEXT, envelope TEXT,
              PRIMARY KEY(tenant,agent,version));
            CREATE TABLE IF NOT EXISTS grant_record(id TEXT PRIMARY KEY, tenant TEXT, envelope TEXT, enabled INTEGER);
            CREATE TABLE IF NOT EXISTS job(tenant TEXT, id TEXT, request TEXT, grant_id TEXT, epoch INTEGER,
              reserve INTEGER, period TEXT, route TEXT, units INTEGER, state TEXT, fence INTEGER,
              worker TEXT, lease INTEGER, outcome TEXT, actual INTEGER, PRIMARY KEY(tenant,id));
            CREATE TABLE IF NOT EXISTS audit(seq INTEGER PRIMARY KEY AUTOINCREMENT, tenant TEXT, job TEXT, event TEXT, detail TEXT);
            ''')
    @contextmanager
    def tx(self):
        c=sqlite3.connect(self.path,timeout=15,isolation_level=None);c.row_factory=sqlite3.Row
        try:
            c.execute('BEGIN IMMEDIATE');yield c;c.commit()
        except BaseException:
            c.rollback();raise
        finally:c.close()
    @staticmethod
    def one(c,sql,args=()):return c.execute(sql,args).fetchone()
    @staticmethod
    def event(c,tenant,job,event,detail=None):
        c.execute('INSERT INTO audit(tenant,job,event,detail) VALUES(?,?,?,?)',(tenant,job,event,canon(detail or {})))
    def stage(self,t,outstanding,units,route_limit,weight):
        require(t and all(type(x) is int and x>0 for x in (outstanding,units,route_limit,weight)), 'bad tenant contract')
        with self.tx() as c:
            require(not self.one(c,'SELECT 1 FROM tenant WHERE id=?',(t,)),'tenant already exists')
            c.execute('INSERT INTO tenant VALUES(?,?,?,?,?,?,?)',(t,'staged',1,outstanding,units,route_limit,weight))
    def open_period(self,t,p,budget):
        require(type(budget) is int and budget>0 and p,'bad budget')
        with self.tx() as c:
            row=self.one(c,'SELECT state FROM tenant WHERE id=?',(t,));require(row and row[0] in ('staged','active'),'tenant unavailable')
            require(not self.one(c,'SELECT 1 FROM period WHERE tenant=? AND period=?',(t,p)),'period immutable')
            c.execute("INSERT INTO period VALUES(?,?,?,'open')",(t,p,budget))
    def close_period(self,t,p):
        with self.tx() as c:
            require(c.execute("UPDATE period SET state='closed' WHERE tenant=? AND period=? AND state='open'",(t,p)).rowcount==1,'not open')
            self.event(c,t,'','close-period',{'period':p})
    def register(self,envelope):
        x=verified(self.release_key,'release-v1',envelope)
        require(set(x)=={'tenant','agent','version','image','evaluation','policy','routes','route_digests','pass','expires'},'release schema')
        require(x['pass'] is True and all(isinstance(x[k],str) and x[k] for k in ('tenant','agent','version')),'failed evidence')
        require(all(isinstance(x[k],str) and len(x[k])==64 and all(ch in '0123456789abcdef' for ch in x[k]) for k in ('image','evaluation','policy')),'bad evidence digest')
        require(type(x['expires']) is int and x['expires']>0,'bad evidence expiry')
        require(isinstance(x['routes'],list) and x['routes'] and all(isinstance(r,str) and r in ROUTES for r in x['routes']) and len(set(x['routes']))==len(x['routes']),'bad routes')
        require(x['route_digests']=={r:digest(asdict(ROUTES[r])) for r in x['routes']},'route descriptor mismatch')
        with self.tx() as c:
            t=self.one(c,'SELECT state FROM tenant WHERE id=?',(x['tenant'],));require(t and t[0] in ('staged','active'),'tenant unavailable')
            require(not self.one(c,'SELECT 1 FROM release WHERE tenant=? AND agent=? AND version=?',(x['tenant'],x['agent'],x['version'])),'immutable release')
            c.execute('INSERT INTO release VALUES(?,?,?,?)',(x['tenant'],x['agent'],x['version'],canon(envelope)))
    def grant(self,envelope):
        g=verified(self.grant_key,'delegation-v1',envelope)
        require(set(g)=={'id','tenant','agent','release','actor','subject','purpose','resource','route','version','operation','audience','max_units','expires'},'grant schema')
        require(all(isinstance(g[k],str) and g[k] for k in g if k not in ('max_units','expires')),'empty scope')
        require(type(g['max_units']) is int and 0<g['max_units']<=1000 and type(g['expires']) is int and g['expires']>0,'grant bounds')
        r=ROUTES.get(g['route']);require(r and (g['version'],g['operation'],g['audience'])==(r.version,r.operation,r.audience),'route contract mismatch')
        with self.tx() as c:
            t=self.one(c,'SELECT state FROM tenant WHERE id=?',(g['tenant'],));require(t and t[0] in ('staged','active'),'tenant unavailable')
            rel=self.one(c,'SELECT envelope FROM release WHERE tenant=? AND agent=? AND version=?',(g['tenant'],g['agent'],g['release']))
            require(rel and g['route'] in verified(self.release_key,'release-v1',json.loads(rel[0]))['routes'],'release route not approved')
            require(not self.one(c,'SELECT 1 FROM grant_record WHERE id=?',(g['id'],)),'immutable grant')
            c.execute('INSERT INTO grant_record VALUES(?,?,?,1)',(g['id'],g['tenant'],canon(envelope)))
    def activate(self,t,expected_agents,now):
        """Golden path checks only declared local fixtures; no deployment implied."""
        with self.tx() as c:
            row=self.one(c,'SELECT state FROM tenant WHERE id=?',(t,));require(row and row[0]=='staged','not staged')
            rel=[verified(self.release_key,'release-v1',json.loads(x[0])) for x in c.execute('SELECT envelope FROM release WHERE tenant=?',(t,))]
            grants=[verified(self.grant_key,'delegation-v1',json.loads(x[0])) for x in c.execute('SELECT envelope FROM grant_record WHERE tenant=? AND enabled=1',(t,))]
            require(bool(expected_agents) and set(expected_agents)=={x['agent'] for x in rel},'incomplete release inventory')
            require(self.one(c,"SELECT 1 FROM period WHERE tenant=? AND state='open'",(t,)),'missing budget')
            for x in rel:
                require(now<x['expires'],'expired evaluation')
                for route in x['routes']:
                    require(any(g['agent']==x['agent'] and g['release']==x['version'] and g['route']==route and now<g['expires'] for g in grants),'unbound route')
            c.execute("UPDATE tenant SET state='active' WHERE id=?",(t,));self.event(c,t,'','activated')
    def _check(self,c,call,gid,authenticated_actor,now):
        t=self.one(c,'SELECT * FROM tenant WHERE id=?',(call.tenant,));require(t and t['state']=='active','tenant inactive')
        require(call.actor==authenticated_actor,'actor mismatch')
        row=self.one(c,'SELECT * FROM grant_record WHERE id=? AND tenant=? AND enabled=1',(gid,call.tenant));require(row,'grant absent or revoked')
        g=verified(self.grant_key,'delegation-v1',json.loads(row['envelope']))
        require(now<g['expires'],'grant expired')
        for field in ('tenant','agent','release','actor','subject','purpose','resource','route','version','operation','audience'):
            require(getattr(call,field)==g[field], 'scope mismatch: '+field)
        require(type(call.units) is int and 0<call.units<=g['max_units'] and call.id,'unit bound')
        rel=self.one(c,'SELECT envelope FROM release WHERE tenant=? AND agent=? AND version=?',(call.tenant,call.agent,call.release));require(rel,'no release')
        x=verified(self.release_key,'release-v1',json.loads(rel[0]));require(now<x['expires'] and call.route in x['routes'] and x['route_digests'].get(call.route)==digest(asdict(ROUTES[call.route])),'release expired or route absent/mutated')
        return t
    def _job(self,c,t,j):
        row=self.one(c,'SELECT * FROM job WHERE tenant=? AND id=?',(t,j));require(row,'job not found');return row
    def admit(self,call,gid,authenticated_actor,now):
        with self.tx() as c:
            t=self._check(c,call,gid,authenticated_actor,now)
            prior=self.one(c,'SELECT * FROM job WHERE tenant=? AND id=?',(call.tenant,call.id));request=canon(asdict(call))
            if prior:
                require(prior['request']==request and prior['grant_id']==gid and prior['epoch']==t['epoch'] and prior['state']!='cancelled','idempotency conflict or stale')
                return dict(prior)
            p=self.one(c,'SELECT * FROM period WHERE tenant=? AND period=?',(call.tenant,call.period));require(p and p['state']=='open','period not open')
            active="state IN ('queued','leased','sent','unknown')"
            count,units=c.execute(f'SELECT COUNT(*),COALESCE(SUM(units),0) FROM job WHERE tenant=? AND {active}',(call.tenant,)).fetchone()
            route_count=c.execute(f'SELECT COUNT(*) FROM job WHERE tenant=? AND route=? AND {active}',(call.tenant,call.route)).fetchone()[0]
            require(count<t['outstanding'] and units+call.units<=t['units'] and route_count<t['route_limit'],'capacity quota')
            balance=c.execute(f'SELECT COALESCE(SUM(actual),0)+COALESCE(SUM(CASE WHEN {active} THEN reserve ELSE 0 END),0) FROM job WHERE tenant=? AND period=?',(call.tenant,call.period)).fetchone()[0]
            reserve=call.units*ROUTES[call.route].price;require(balance+reserve<=p['budget'],'period budget')
            c.execute('INSERT INTO job VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',(call.tenant,call.id,request,gid,t['epoch'],reserve,call.period,call.route,call.units,'queued',0,None,None,None,None))
            self.event(c,call.tenant,call.id,'admitted',{'reserve':reserve,'period':call.period})
            return dict(self._job(c,call.tenant,call.id))
    def _current(self,c,j,now):
        call=Call(**json.loads(j['request']));t=self._check(c,call,j['grant_id'],call.actor,now);require(j['epoch']==t['epoch'],'policy epoch changed');return call
    def claim(self,t,j,worker,now,ttl):
        require(worker and type(ttl) is int and ttl>0,'bad worker lease')
        with self.tx() as c:
            row=self._job(c,t,j);self._current(c,row,now)
            require(row['state']=='queued' or (row['state']=='leased' and now>=row['lease']),'not reclaimable')
            fence=row['fence']+1;c.execute("UPDATE job SET state='leased',worker=?,lease=?,fence=? WHERE tenant=? AND id=?",(worker,now+ttl,fence,t,j));self.event(c,t,j,'claimed',{'worker':worker,'fence':fence});return fence
    def prepare_send(self,t,j,worker,fence,now,observed_image):
        """Commit intent before send. Crash after this step is conservatively unknown."""
        with self.tx() as c:
            row=self._job(c,t,j);call=self._current(c,row,now)
            require(row['state']=='leased' and row['worker']==worker and row['fence']==fence and now<row['lease'],'stale worker')
            rel=self.one(c,'SELECT envelope FROM release WHERE tenant=? AND agent=? AND version=?',(t,call.agent,call.release))
            x=verified(self.release_key,'release-v1',json.loads(rel[0]));require(observed_image==x['image'],'workload digest mismatch')
            c.execute("UPDATE job SET state='sent' WHERE tenant=? AND id=?",(t,j));self.event(c,t,j,'send-intent',{'fence':fence})
            route=ROUTES[call.route]
            return {'key':digest([t,j]),'fence':fence,'endpoint':route.endpoint,'audience':route.audience,'version':route.version,'operation':route.operation,'request_digest':digest(asdict(call))}
    def cancel(self,t,j):
        with self.tx() as c:
            row=self._job(c,t,j)
            if row['state'] in ('queued','leased'):state='cancelled'
            elif row['state'] in ('sent','unknown'):state='unknown'
            else:return row['state']
            c.execute('UPDATE job SET state=?,fence=fence+1 WHERE tenant=? AND id=?',(state,t,j));self.event(c,t,j,'cancel-request',{'state':state});return state
    def expire(self,t,j,now):
        with self.tx() as c:
            row=self._job(c,t,j);require(row['state']=='sent' and now>=row['lease'],'no expired send')
            c.execute("UPDATE job SET state='unknown',fence=fence+1 WHERE tenant=? AND id=?",(t,j));self.event(c,t,j,'send-unknown')
    def revoke(self,gid):
        with self.tx() as c:
            g=self.one(c,'SELECT tenant FROM grant_record WHERE id=?',(gid,));require(g,'unknown grant')
            c.execute('UPDATE grant_record SET enabled=0 WHERE id=?',(gid,));c.execute('UPDATE tenant SET epoch=epoch+1 WHERE id=?',(g[0],));self.event(c,g[0],'','revoked',{'grant':gid})
    def retire(self,t):
        with self.tx() as c:
            require(c.execute("UPDATE tenant SET state='retired',epoch=epoch+1 WHERE id=?",(t,)).rowcount==1,'unknown tenant')
            c.execute('UPDATE grant_record SET enabled=0 WHERE tenant=?',(t,))
            c.execute("UPDATE job SET state='cancelled',fence=fence+1 WHERE tenant=? AND state IN ('queued','leased')",(t,))
            c.execute("UPDATE job SET state='unknown',fence=fence+1 WHERE tenant=? AND state='sent'",(t,));self.event(c,t,'','retired')
    def reconcile(self,envelope):
        """Independent, signed synthetic meter, never a worker's self-report."""
        x=verified(self.meter_key,'meter-v1',envelope)
        require(set(x)=={'tenant','id','request_digest','route','period','actual_units','outcome','result_digest'},'meter schema')
        require(x['outcome'] in ('completed','cancelled','failed') and type(x['actual_units']) is int and 0<=x['actual_units']<=10**6,'bad outcome')
        require(isinstance(x['result_digest'],str) and len(x['result_digest'])==64 and all(ch in '0123456789abcdef' for ch in x['result_digest']),'bad result digest')
        with self.tx() as c:
            j=self._job(c,x['tenant'],x['id']);require(x['request_digest']==digest(json.loads(j['request'])) and x['route']==j['route'] and x['period']==j['period'],'wrong obligation')
            fingerprint=digest(x);amount=x['actual_units']*ROUTES[j['route']].price
            if j['state'] in ('settled','overrun'):
                require(j['outcome']==fingerprint,'conflicting receipt');return j['actual']
            require(j['state'] in ('sent','unknown'),'no dispatched obligation')
            state='overrun' if amount>j['reserve'] else 'settled'
            c.execute('UPDATE job SET state=?,outcome=?,actual=? WHERE tenant=? AND id=?',(state,fingerprint,amount,x['tenant'],x['id']))
            if state=='overrun':c.execute("UPDATE tenant SET state=CASE WHEN state='retired' THEN state ELSE 'suspended' END,epoch=epoch+1 WHERE id=?",(x['tenant'],))
            self.event(c,x['tenant'],x['id'],state,{'actual':amount,'period':j['period'],'outcome':x['outcome']});return amount
    def deliver(self,t,j,gid,actor,receipt,result,now):
        x=verified(self.meter_key,'meter-v1',receipt)
        with self.tx() as c:
            row=self._job(c,t,j);call=self._current(c,row,now)
            require(actor==call.actor and gid==row['grant_id'] and row['state']=='settled' and row['outcome']==digest(x) and x['outcome']=='completed' and x['result_digest']==digest(result),'delivery rejected')
            require(not self.one(c,"SELECT 1 FROM audit WHERE tenant=? AND job=? AND event='cancel-request'",(t,j)),'cancelled delivery')
            self.event(c,t,j,'delivered');return result
    def totals(self,t,p):
        with self.tx() as c:
            spent,reserved=c.execute("SELECT COALESCE(SUM(actual),0),COALESCE(SUM(CASE WHEN state IN ('queued','leased','sent','unknown') THEN reserve ELSE 0 END),0) FROM job WHERE tenant=? AND period=?",(t,p)).fetchone()
            return {'spent':spent,'reserved':reserved}


def deficit_schedule(queues,weights,quantum=1):
    """Finite, saturated fixture; costs are predicted scalar capacity units, not time."""
    require(type(quantum) is int and quantum>0 and set(queues)==set(weights),'invalid schedule')
    require(all(type(v) is int and v>0 for v in weights.values()),'invalid weights')
    require(all(type(cost) is int and 0<cost<=1000 for q in queues.values() for _,cost in q),'invalid cost')
    q={k:deque(v) for k,v in queues.items()};deficit=dict.fromkeys(q,0);out=[]
    while any(q.values()):
        for t in sorted(q):
            if not q[t]:deficit[t]=0;continue
            deficit[t]+=weights[t]*quantum
            while q[t] and q[t][0][1]<=deficit[t]:
                job,cost=q[t].popleft();deficit[t]-=cost;out.append((t,job,cost))
            if not q[t]:deficit[t]=0
    return out


def allocate_shared(total,weights):
    """Exact integer largest-remainder allocation, including signed credits."""
    require(type(total) is int and bool(weights) and all(type(w) is int and w>=0 for w in weights.values()) and sum(weights.values())>0,'invalid allocation')
    sign=-1 if total<0 else 1;den=sum(weights.values());n=abs(total)
    floors={k:n*w//den for k,w in weights.items()};remainders={k:n*w%den for k,w in weights.items()}
    for k in sorted(weights,key=lambda k:(-remainders[k],k))[:n-sum(floors.values())]:floors[k]+=1
    return {k:sign*v for k,v in floors.items()}


def fixture_keys():
    # PUBLIC deterministic seeds for this test only, never deploy these keys.
    return tuple(Ed25519PrivateKey.from_private_bytes(sha256(('PUBLIC TEST '+x).encode()).digest()) for x in ('release','grant','meter'))


def make_fixture(path):
    rk,gk,mk=fixture_keys();f=Assurance(path,rk.public_key(),gk.public_key(),mk.public_key())
    for i,t in enumerate(DEPARTMENTS):
        f.stage(t,4+i,40+10*i,2,1+i%2);f.open_period(t,'P1',500)
        for agent,routes in [('assistant',['model','mcp']),('reviewer',['a2a'])]:
            f.register(signed(rk,'release-v1',{'tenant':t,'agent':agent,'version':'r1','image':digest([t,agent,'image']),'evaluation':digest([t,agent,'fixture-pass']),'policy':digest([t,'policy']),'routes':routes,'route_digests':{r:digest(asdict(ROUTES[r])) for r in routes},'pass':True,'expires':1000}))
            for route in routes:
                r=ROUTES[route];f.grant(signed(gk,'delegation-v1',{'id':f'{t}:{agent}:{route}','tenant':t,'agent':agent,'release':'r1','actor':t+'-worker','subject':t+'-customer','purpose':'service','resource':'case-1','route':route,'version':r.version,'operation':r.operation,'audience':r.audience,'max_units':20,'expires':500}))
        f.activate(t,['assistant','reviewer'],0)
    return f


def fixture_call(t='retail',id='j1',route='model',period='P1',units=10):
    r=ROUTES[route];agent='reviewer' if route=='a2a' else 'assistant'
    return Call(id,t,agent,'r1',t+'-worker',t+'-customer','service','case-1',route,r.version,r.operation,r.audience,units,period)


def grant_id(call):return f'{call.tenant}:{call.agent}:{call.route}'


def meter(call,units,result,outcome='completed'):
    return signed(fixture_keys()[2],'meter-v1',{'tenant':call.tenant,'id':call.id,'request_digest':digest(asdict(call)),'route':call.route,'period':call.period,'actual_units':units,'outcome':outcome,'result_digest':digest(result)})
