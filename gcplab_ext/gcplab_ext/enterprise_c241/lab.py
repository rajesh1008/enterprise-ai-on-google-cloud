"""Local fixture only: signed events, durable intents and separate CI evidence.
Keys are public test fixtures, not production credentials. No network or provider calls.
"""
import hashlib, json, sqlite3, subprocess, sys, tempfile, os, importlib.metadata as metadata
from contextlib import closing, contextmanager
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.exceptions import InvalidSignature
from jsonschema import Draft202012Validator

def raw(x): return json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()
def sha(x): return hashlib.sha256(x).hexdigest()
def digest(x): return sha(raw(x))
class Denied(ValueError): pass
class Unknown(RuntimeError): pass
# Known deterministic keys solely for repeatable tests.
KEYS={r:Ed25519PrivateKey.from_private_bytes(hashlib.sha256(('fixture-c241:'+r).encode()).digest()) for r in ('connector','identity','reviewer','runner','sink','publisher')}
def sign(role,payload): return {'role':role,'payload':payload,'signature':KEYS[role].sign(raw({'role':role,'payload':payload})).hex()}
def verify(envelope,role):
    try:
        if set(envelope)!={'role','payload','signature'} or envelope['role']!=role: raise Denied('role')
        KEYS[role].public_key().verify(bytes.fromhex(envelope['signature']),raw({'role':role,'payload':envelope['payload']}))
        return envelope['payload']
    except (InvalidSignature,KeyError,TypeError,ValueError) as exc: raise Denied('signature or role') from exc
@contextmanager
def transaction(path):
    with closing(sqlite3.connect(path,timeout=10)) as db:
        db.execute('BEGIN IMMEDIATE')
        with db: yield db
class Connector:
    def __init__(self,path):
        self.path=path
        with transaction(path) as db:
            db.execute('CREATE TABLE IF NOT EXISTS events(tenant TEXT,kind TEXT,id TEXT,rev INTEGER,payload TEXT,PRIMARY KEY(tenant,kind,id))')
            db.execute('CREATE TABLE IF NOT EXISTS cursors(tenant TEXT PRIMARY KEY,seq INTEGER,page_hash TEXT)')
    def apply(self,envelope):
        p=verify(envelope,'connector'); tenant,seq,events=p['tenant'],p['seq'],p['events']; h=digest(p)
        with transaction(self.path) as db:
            old=db.execute('SELECT seq,page_hash FROM cursors WHERE tenant=?',(tenant,)).fetchone()
            if old and (seq,h)==old:return 'replay'
            if type(seq) is not int or seq!=(old[0]+1 if old else 1):raise Denied('gap or conflicting page')
            for e in events:
                if e['tenant']!=tenant or e['kind'] not in ('doc','group','destination'):raise Denied('event scope')
                rev=e['rev'];k=(tenant,e['kind'],e['id']);s=raw(e).decode()
                if type(rev) is not int or rev<1:raise Denied('revision')
                previous=db.execute('SELECT rev,payload FROM events WHERE tenant=? AND kind=? AND id=?',k).fetchone()
                if previous and rev<previous[0]:continue  # stale delivery cannot resurrect
                if previous and rev==previous[0]:
                    if s!=previous[1]:raise Denied('revision collision')
                    continue
                db.execute('INSERT OR REPLACE INTO events VALUES(?,?,?,?,?)',(*k,rev,s))
            db.execute('INSERT OR REPLACE INTO cursors VALUES(?,?,?)',(tenant,seq,h))
        return 'applied'
    @staticmethod
    def current(db,tenant,kind,id):
        r=db.execute('SELECT payload FROM events WHERE tenant=? AND kind=? AND id=?',(tenant,kind,id)).fetchone()
        return json.loads(r[0]) if r else None
    def identity(self,envelope,now):
        p=verify(envelope,'identity')
        if p.get('aud')!='knowledge-workspace' or type(p.get('exp')) is not int or p['exp']<=now:raise Denied('identity expiry/audience')
        return p['tenant'],p['subject']
    def allowed(self,db,tenant,subject,record):
        if not record or record['deleted']:return False
        principals={'u:'+subject}
        for (s,) in db.execute('SELECT payload FROM events WHERE tenant=? AND kind=?',(tenant,'group')):
            g=json.loads(s)
            if not g['deleted'] and subject in g['members']:principals.add('g:'+g['id'])
        return bool(principals.intersection(record['readers']))
    def cite(self,identity,term,now):
        t,u=self.identity(identity,now)
        with transaction(self.path) as db:
            out=[]
            for (s,) in db.execute('SELECT payload FROM events WHERE tenant=? AND kind=? ORDER BY id',(t,'doc')):
                d=json.loads(s)
                if self.allowed(db,t,u,d) and term.casefold() in d['body'].casefold():out.append({'tenant':t,'id':d['id'],'rev':d['rev'],'digest':digest(d),'text':d['body']})
            return out
    def check_delivery(self,identity,req,now):
        t,u=self.identity(identity,now)
        if (t,u)!=(req['tenant'],req['actor']) or not req['recipients'] or not req['citations']:raise Denied('actor or empty scope')
        if len(set(req['recipients']))!=len(req['recipients']):raise Denied('duplicate recipients')
        with transaction(self.path) as db:
            dest=self.current(db,t,'destination',req['destination'])
            if not dest or dest['deleted'] or dest['rev']!=req['destination_rev'] or u not in dest['writers'] or not set(req['recipients'])<=set(dest['recipients']):raise Denied('destination ACL')
            for c in req['citations']:
                d=self.current(db,t,'doc',c['id'])
                if not d or c!={'tenant':t,'id':d['id'],'rev':d['rev'],'digest':digest(d),'text':d['body']}:raise Denied('citation')
                if not all(self.allowed(db,t,s,d) for s in [u,*req['recipients']]):raise Denied('recipient ACL')
            if req['body']!='\n'.join(c['text'] for c in req['citations']):raise Denied('body')
        return True
class Sink:
    """Separate SQLite effect store. Intentionally non-idempotent send; no auto retries."""
    def __init__(self,path):
        self.path=path
        with transaction(path) as db:db.execute('CREATE TABLE IF NOT EXISTS effect(seq INTEGER PRIMARY KEY AUTOINCREMENT, id TEXT, digest TEXT)')
    def send(self,req):
        with transaction(self.path) as db:db.execute('INSERT INTO effect(id,digest) VALUES(?,?)',(req['id'],digest(req)))
    def evidence(self,req):
        with transaction(self.path) as db:rows=db.execute('SELECT digest FROM effect WHERE id=? ORDER BY seq',(req['id'],)).fetchall()
        return sign('sink',{'id':req['id'],'digest':digest(req),'matches':sum(x[0]==digest(req) for x in rows),'total':len(rows)})
class Workspace:
    def __init__(self,path,connector,sink):
        self.path,self.connector,self.sink=path,connector,sink
        with transaction(path) as db:
            db.execute('CREATE TABLE IF NOT EXISTS intents(id TEXT PRIMARY KEY,hash TEXT,state TEXT)')
            db.execute('CREATE TABLE IF NOT EXISTS revoked(approval TEXT PRIMARY KEY)')
    def revoke(self,approval):
        with transaction(self.path) as db:db.execute('INSERT OR IGNORE INTO revoked VALUES(?)',(digest(approval),))
    def send(self,identity,req,approval,now=1,fail=None):
        a=verify(approval,'reviewer'); h=digest(req)
        if a!={'request':h,'exp':a.get('exp'),'policy':1} or type(a['exp']) is not int or a['exp']<=now:raise Denied('approval')
        self.connector.check_delivery(identity,req,now)
        with transaction(self.path) as db:
            if db.execute('SELECT 1 FROM revoked WHERE approval=?',(digest(approval),)).fetchone():raise Denied('revoked')
            old=db.execute('SELECT hash,state FROM intents WHERE id=?',(req['id'],)).fetchone()
            if old:
                if old[0]!=h:raise Denied('conflict')
                return old[1] # no redispatch for unknown
            db.execute('INSERT INTO intents VALUES(?,?,?)',(req['id'],h,'UNKNOWN'))
        if fail=='before':raise Unknown('after intent before send')
        self.sink.send(req)
        if fail=='after':raise Unknown('after send before ack')
        return self.reconcile(req,self.sink.evidence(req))
    def reconcile(self,req,evidence):
        p=verify(evidence,'sink');h=digest(req)
        if p.get('id')!=req['id'] or p.get('digest')!=h:raise Denied('wrong receipt')
        with transaction(self.path) as db:
            row=db.execute('SELECT hash,state FROM intents WHERE id=?',(req['id'],)).fetchone()
            if not row or row[0]!=h:raise Denied('unknown intent')
            if row[1]=='COMMITTED':return row[1]
            if p['total']==p['matches']==1:
                db.execute('UPDATE intents SET state=? WHERE id=?',('COMMITTED',req['id']));return 'COMMITTED'
            return 'UNKNOWN' # absence alone never authorises resend

def event(tenant,kind,id,rev,deleted=False,**kwargs):return dict(tenant=tenant,kind=kind,id=id,rev=rev,deleted=deleted,**kwargs)
def page(seq,events,tenant='bank'):return sign('connector',dict(tenant=tenant,seq=seq,events=events))
def identity(subject,tenant='bank',exp=100):return sign('identity',dict(tenant=tenant,subject=subject,exp=exp,aud='knowledge-workspace'))
def init_connector(path):
    c=Connector(path)
    c.apply(page(1,[event('bank','doc','policy',1,body='refund 35',readers=['g:ops']),event('bank','group','ops',1,members=['alice','bob']),event('bank','destination','mail',1,writers=['alice'],recipients=['bob'])]))
    c.apply(page(1,[event('other','doc','policy',1,body='refund foreign',readers=['u:alice'])],'other'))
    return c
def request(c,id='send1'):
    cites=c.cite(identity('alice'),'refund',1)
    return dict(id=id,tenant='bank',actor='alice',destination='mail',destination_rev=1,recipients=['bob'],citations=cites,body='\n'.join(x['text'] for x in cites))
def approval(req):return sign('reviewer',dict(request=digest(req),exp=10,policy=1))

# Constrained JSON Schema for static infrastructure configuration; not Terraform provider schema.
SCHEMA={'type':'object','additionalProperties':False,'required':['resource','location','public_access_prevention','uniform_bucket_level_access','retention_days'],'properties':{'resource':{'const':'google_storage_bucket.synthetic'},'location':{'const':'EU'},'public_access_prevention':{'const':'enforced'},'uniform_bucket_level_access':{'const':True},'retention_days':{'type':'integer','minimum':30,'maximum':365}}}
def validate_infra(conf):
    if list(Draft202012Validator(SCHEMA).iter_errors(conf)):raise Denied('static schema')
    return digest(conf)
def good_infra():return dict(resource='google_storage_bucket.synthetic',location='EU',public_access_prevention='enforced',uniform_bucket_level_access=True,retention_days=90)
def inventory():
    result=[]
    for name in ['cryptography','jsonschema','pytest']:
        d=metadata.distribution(name); text=d.read_text('METADATA')
        result.append(dict(name=d.metadata['Name'],version=d.version,metadata_sha256=sha(text.encode()),license_expression=d.metadata.get('License-Expression'),license=d.metadata.get('License')))
    return result

def promote(template,approval_envelope,department,current_version):
    p=verify(approval_envelope,'publisher')
    if p!={'digest':digest(template),'department':department,'version':current_version+1}:raise Denied('promotion scope')
    if template['department']!=department or template['version']!=current_version+1 or template['actions']!=['read','draft'] or template['external_send'] is not False:raise Denied('template policy')
    return digest(template)

# Fixed pre-authored candidate snippets; no arbitrary input code is executed.
BASE='def total(xs):\n    return sum(xs)\n'
FIX='def total(xs):\n    if any(type(x) is not int or x < 0 for x in xs):\n        raise ValueError("invalid")\n    return sum(xs)\n'
BAD='def total(xs):\n    return sum(max(0,x) for x in xs)\n'
TEST='''import unittest\nfrom amounts import total\nclass Acceptance(unittest.TestCase):\n def test_total(self): self.assertEqual(total([2,3]),5)\n def test_empty(self): self.assertEqual(total([]),0)\n def test_negative(self):\n  with self.assertRaises(ValueError): total([-1])\n def test_bool(self):\n  with self.assertRaises(ValueError): total([True])\n def test_float(self):\n  with self.assertRaises(ValueError): total([1.2])\n'''
def repo_experiment(candidate=FIX,mode='approved'):
    if candidate not in (BASE,FIX,BAD) or mode not in ('approved','revoked','stale','tampered','unapproved'):raise Denied('fixture only')
    with tempfile.TemporaryDirectory() as td:
        p=Path(td);env={**os.environ,'GIT_AUTHOR_DATE':'2026-12-02T00:00:00Z','GIT_COMMITTER_DATE':'2026-12-02T00:00:00Z','GIT_CONFIG_NOSYSTEM':'1','GIT_CONFIG_GLOBAL':'/dev/null'}
        def git(*args):return subprocess.check_output(['git','-C',str(p),*args],env=env,stderr=subprocess.STDOUT,text=True).strip()
        git('init','-b','main');git('config','user.name','Fixture');git('config','user.email','fixture@example.invalid');(p/'amounts.py').write_text(BASE);git('add','.');git('commit','-m','base');base=git('rev-parse','HEAD')
        git('checkout','-b','candidate');(p/'amounts.py').write_text(candidate);git('add','.');git('commit','--allow-empty','-m','candidate');head=git('rev-parse','HEAD');diff=sha(subprocess.check_output(['git','-C',str(p),'diff',base,head],env=env))
        # The runner obtains committed bytes and externally held acceptance tests in another directory.
        runner_code=subprocess.check_output(['git','-C',str(p),'show',head+':amounts.py'],env=env)
        with tempfile.TemporaryDirectory() as rd:
            q=Path(rd);(q/'amounts.py').write_bytes(runner_code);(q/'test_acceptance.py').write_text(TEST)
            result=subprocess.run([sys.executable,'-m','unittest','-q'],cwd=q,capture_output=True,text=True,timeout=10)
        record={'base':base,'head':head,'diff':diff,'test_sha':sha(TEST.encode()),'code_sha':sha(runner_code),'result':'PASS' if result.returncode==0 else 'FAIL'}
        ci=sign('runner',record);review=sign('reviewer',{'ci':digest(ci),'base':base,'head':head,'policy':1})
        if mode=='tampered':ci={'role':'runner','payload':{**record,'result':'PASS'},'signature':'00'*64}
        git('checkout','main')
        if mode=='stale':(p/'note.txt').write_text('new main');git('add','.');git('commit','-m','advance main')
        before=git('rev-parse','HEAD');reason='accepted'
        # Separate persistent local approval register; fixture reviewer identity only.
        ledger=p/'.git'/'fixture-review.sqlite'
        with transaction(ledger) as db:
            db.execute('CREATE TABLE approval(hash TEXT PRIMARY KEY, revoked INTEGER)')
            if mode!='unapproved':db.execute('INSERT INTO approval VALUES(?,?)',(digest(review),int(mode=='revoked')))
        with transaction(ledger) as db:status=db.execute('SELECT revoked FROM approval WHERE hash=?',(digest(review),)).fetchone()
        ledger.unlink()
        try:
            v=verify(ci,'runner');a=verify(review,'reviewer')
            if status!=(0,) or v['result']!='PASS' or a!={'ci':digest(ci),'base':base,'head':head,'policy':1}:raise Denied('review or tests')
            if v['base']!=base or v['head']!=head or v['diff']!=diff or v['test_sha']!=sha(TEST.encode()) or v['code_sha']!=sha(runner_code):raise Denied('runner scope')
            if before!=base:raise Denied('stale base')
            git('update-ref','refs/heads/main',head,base) # compare-and-swap, not an unchecked merge
        except Denied as ex:reason=str(ex)
        return dict(record=record,ci=ci,review=review,mode=mode,main_before=before,main_after=git('rev-parse','refs/heads/main'),decision='ACCEPT' if reason=='accepted' else 'HOLD',reason=reason)
