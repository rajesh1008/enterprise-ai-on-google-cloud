"""Deterministic synthetic contracts; no cloud calls or untrusted code execution."""
import hashlib, json, sqlite3, tempfile, subprocess, os, sys, re
from pathlib import Path
from dataclasses import dataclass, asdict
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.exceptions import InvalidSignature

def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(',', ':'), ensure_ascii=False).encode()
def digest(obj):
    return hashlib.sha256(canonical(obj)).hexdigest()
class Denied(ValueError): pass
@dataclass(frozen=True)
class User:
    tenant: str
    subject: str
@dataclass(frozen=True)
class Citation:
    source: str
    revision: int
    acl_revision: int
    content_digest: str
    excerpt: str

class Knowledge:
    """Authoritative local state; index is intentionally a separate snapshot."""
    def __init__(self):
        self.db=sqlite3.connect(':memory:')
        self.db.executescript('''CREATE TABLE source(id TEXT PRIMARY KEY, tenant TEXT, rev INTEGER, aclrev INTEGER, body TEXT, readers TEXT, withdrawn INTEGER);
        CREATE TABLE member(tenant TEXT, subject TEXT, grp TEXT, PRIMARY KEY(tenant,subject,grp));
        CREATE TABLE idx(id TEXT PRIMARY KEY, tenant TEXT, rev INTEGER, aclrev INTEGER, body TEXT);''')
    def put(self,id,tenant,rev,aclrev,body,readers,withdrawn=0):
        old=self.db.execute('SELECT tenant,rev,aclrev,body,readers,withdrawn FROM source WHERE id=?',(id,)).fetchone()
        readers=json.dumps(sorted(readers))
        if old and (tenant!=old[0] or rev<old[1] or aclrev<old[2] or (rev==old[1] and body!=old[3]) or (aclrev==old[2] and (readers!=old[4] or withdrawn!=old[5]))): raise Denied('revision')
        self.db.execute('INSERT OR REPLACE INTO source VALUES(?,?,?,?,?,?,?)',(id,tenant,rev,aclrev,body,readers,withdrawn)); self.db.commit()
    def sync(self):
        with self.db:
            self.db.execute('DELETE FROM idx');self.db.execute('INSERT INTO idx SELECT id,tenant,rev,aclrev,body FROM source WHERE withdrawn=0')
    def allowed(self,id,user):
        row=self.db.execute('SELECT tenant,rev,aclrev,body,readers,withdrawn FROM source WHERE id=?',(id,)).fetchone()
        if not row or row[0]!=user.tenant or row[5]: return None
        principals={'u:'+user.subject}|{'g:'+x[0] for x in self.db.execute('SELECT grp FROM member WHERE tenant=? AND subject=?',(user.tenant,user.subject))}
        return row if principals.intersection(json.loads(row[4])) else None
    def query(self,user,term,limit=5):
        # Exact token matcher, not semantic retrieval; no forbidden snippets exposed.
        if not re.fullmatch(r'[a-zA-Z0-9]{1,40}',term) or not 1<=limit<=20: raise Denied('query')
        out=[]
        for id,rev,aclrev,body in self.db.execute('SELECT id,rev,aclrev,body FROM idx WHERE tenant=? ORDER BY id',(user.tenant,)):
            row=self.allowed(id,user)
            if row is None or (rev,aclrev,body)!=(row[1],row[2],row[3]):continue
            if term.lower() in re.findall(r'\w+',body.lower()):out.append(Citation(id,rev,aclrev,digest(body),body))
        return out[:limit]
    def deliver(self,cites,audience):
        if not cites or not audience: raise Denied('empty')
        for c in cites:
            for user in audience:
                row=self.allowed(c.source,user)
                if row is None or (row[1],row[2],digest(row[3]),row[3])!=(c.revision,c.acl_revision,c.content_digest,c.excerpt):raise Denied('stale or inaccessible citation')
        return '\n'.join(c.excerpt for c in cites)

class Approvals:
    """Separate fixture signing key; bound action and current policy revision."""
    def __init__(self,key):self.key=key;self.public=key.public_key()
    def sign(self,request,expires,revision):
        record={'request':digest(request),'expires':expires,'policy':revision,'role':'reviewer'}
        return record,self.key.sign(canonical(record)).hex()
    def check(self,request,approval,now,revision):
        if not approval:raise Denied('approval missing')
        record,sig=approval
        try:self.public.verify(bytes.fromhex(sig),canonical(record))
        except (InvalidSignature,ValueError,TypeError):raise Denied('signature')
        if record!={'request':digest(request),'expires':record.get('expires'),'policy':revision,'role':'reviewer'} or type(record['expires']) is not int or record['expires']<=now:raise Denied('scope or expiry')

class Workspace:
    def __init__(self,knowledge,approvals):
        self.k=knowledge;self.a=approvals;self.rev=1;self.docs={'draft':1};self.effects={};self.owner=User('bank','bob')
    def apply(self,req,citations,audience,approval,now=1):
        if req['op'] not in ('draft','edit','send'):raise Denied('operation')
        # This fixture represents a single owner-scoped mailbox/document.
        if req['target']!='draft' or audience!=[self.owner]:raise Denied('destination scope')
        if req['body']!=self.k.deliver(citations,audience) or req['audience']!=[asdict(u) for u in audience]:raise Denied('body or recipient')
        if req['op']=='send':self.a.check(req,approval,now,self.rev)
        key=req['id'];h=digest(req)
        if key in self.effects:
            if self.effects[key]!=h:raise Denied('conflicting replay')
            return 'replay'
        if req['op']=='edit':
            if self.docs.get(req['target'])!=req['revision']:raise Denied('document revision')
            self.docs[req['target']]+=1
        self.effects[key]=h;return 'committed locally'

# A local, deliberately restricted plan shape. Not a Terraform parser.
def review_plan(plan):
    if set(plan)!={'resource_changes','complete'} or plan['complete'] is not True:raise Denied('incomplete plan')
    for c in plan['resource_changes']:
        if set(c)!={'address','actions','after','unknown'} or c['unknown'] is not False:raise Denied('unknown plan')
        if c['address']!='google_storage_bucket.synthetic' or c['actions'] not in (['create'],['update']):raise Denied('resource or destructive action')
        if c['after']!={'location':'EU','public_access_prevention':'enforced','uniform_bucket_level_access':True}:raise Denied('storage policy')
    if not plan['resource_changes']:raise Denied('empty plan')
    return digest(plan)

BASE='def fee(amount):\n    return amount // 100\n'
FIX='def fee(amount):\n    if type(amount) is not int or amount < 0:\n        raise ValueError("invalid amount")\n    return amount // 100\n'
BAD='def fee(amount):\n    return 0\n'
TEST='''import unittest\nfrom fee import fee\nclass Contract(unittest.TestCase):\n    def test_normal(self): self.assertEqual(fee(250),2)\n    def test_zero(self): self.assertEqual(fee(0),0)\n    def test_negative(self):\n        with self.assertRaises(ValueError): fee(-1)\n    def test_bool(self):\n        with self.assertRaises(ValueError): fee(True)\nif __name__ == '__main__': unittest.main()\n'''

def run_repo(candidate, approval=True, changed_path='fee.py'):
    """Run only pre-authored trusted fixture code; no arbitrary agent patches."""
    if candidate not in (BASE,FIX,BAD):raise Denied('unknown fixture')
    if changed_path!='fee.py':raise Denied('path')
    with tempfile.TemporaryDirectory() as td:
        p=Path(td); env={'PATH':os.environ['PATH'],'HOME':td,'GIT_CONFIG_NOSYSTEM':'1','GIT_CONFIG_GLOBAL':os.devnull,'GIT_AUTHOR_NAME':'Fixture','GIT_AUTHOR_EMAIL':'fixture@example.invalid','GIT_COMMITTER_NAME':'Fixture','GIT_COMMITTER_EMAIL':'fixture@example.invalid','GIT_AUTHOR_DATE':'2026-01-01T00:00:00Z','GIT_COMMITTER_DATE':'2026-01-01T00:00:00Z','LC_ALL':'C','PYTHONDONTWRITEBYTECODE':'1'}
        def git(*args):return subprocess.check_output(['git','-c','core.hooksPath=/dev/null',*args],cwd=p,env=env,stderr=subprocess.DEVNULL,timeout=10).decode().strip()
        git('init','-q','-b','main');(p/'fee.py').write_text(BASE);(p/'test_fee.py').write_text(TEST);git('add','.');git('commit','-qm','baseline');base=git('rev-parse','HEAD');git('checkout','-qb','candidate')
        (p/'fee.py').write_text(candidate);git('add','fee.py');git('commit','-qm','candidate','--allow-empty');head=git('rev-parse','HEAD');diff=git('diff',base,head,'--','fee.py')
        result=subprocess.run([sys.executable,'-I','-B','-c',"import sys,runpy;sys.path.insert(0,'.');runpy.run_path('test_fee.py',run_name='__main__')"],cwd=p,env=env,capture_output=True,text=True,timeout=10)
        status='PASS' if result.returncode==0 else 'FAIL'; receipt={'base':base,'head':head,'diff_sha256':hashlib.sha256(diff.encode()).hexdigest(),'test_sha256':hashlib.sha256(TEST.encode()).hexdigest(),'test_status':status,'test_count':4,'changed_files':git('diff','--name-only',base,head).splitlines()}
        # The trusted reviewer signs the exact base/head/test/diff receipt.
        a=Approvals(Ed25519PrivateKey.from_private_bytes(bytes([7])*32));sig=a.sign(receipt,10,1) if approval else None
        if status=='PASS' and receipt['changed_files']==['fee.py'] and sig:
            a.check(receipt,sig,1,1);receipt['approval_record'],receipt['approval_signature']=sig;git('checkout','-q','main');git('merge','--ff-only','candidate');receipt['decision']='MERGED_LOCAL'
        else:receipt['decision']='HOLD'
        receipt['main']=git('rev-parse','main');return receipt

def fixture():
    k=Knowledge();a=User('bank','alice');b=User('bank','bob');f=User('foreign','alice')
    k.put('public','bank',1,1,'refund policy 35 pounds',['u:alice','u:bob']);k.put('private','bank',1,1,'refund restricted case',['g:ops']);k.put('foreign','foreign',1,1,'refund foreign record',['u:alice']);k.db.execute('INSERT INTO member VALUES(?,?,?)',('bank','alice','ops'));k.db.commit();k.sync();return k,a,b,f

def good_plan():return {'complete':True,'resource_changes':[{'address':'google_storage_bucket.synthetic','actions':['create'],'unknown':False,'after':{'location':'EU','public_access_prevention':'enforced','uniform_bucket_level_access':True}}]}
