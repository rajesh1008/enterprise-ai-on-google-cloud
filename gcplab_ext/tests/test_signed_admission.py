import json,sqlite3
import pytest
from gcplab_ext.security.run_signed_admission import trust_fixture,action_fixture,approve
from gcplab_ext.security.signed_admission import ActionGate,SignedCreditLoader,Envelope,sign
from gcplab_ext.security.assurance import canonical,digest,Denied
from gcplab_ext.security.inventory import inventory,match
from gcplab_ext.credit.safe_format import encode
from test_credit import sample_bundle

@pytest.fixture
def action(tmp_path):
    trust,keys=trust_fixture();ex,req,g,a,v,p=action_fixture(keys);gate=ActionGate(tmp_path/'a.db',trust,ex)
    return trust,keys,gate,req,g,a,v,p

def test_allow_replay_and_restart(action):
    t,k,gate,r,g,a,v,p=action
    assert gate.execute(r,g,a,v,p,10)=='ALLOW'
    gate=ActionGate(gate.db,t,gate.expected)
    assert gate.execute(r,g,a,v,p,10)=='DENY' and gate.verify_audit()

@pytest.mark.parametrize('field',['actor','subject','tenant','purpose','resource','tool','audience','endpoint','workload','tool_digest','case','amount'])
def test_mutation(action,field):
    t,k,gate,r,g,a,v,p=action
    assert gate.execute(r|{field:0 if field=='amount' else 'unapproved'},g,a,v,p,10)=='DENY'
    with sqlite3.connect(gate.db) as c:assert c.execute('SELECT COUNT(*) FROM effects').fetchone()[0]==0

@pytest.mark.parametrize('source',['retrieval','memory','tool','agent-discovery'])
def test_untrusted_source(action,source):
    t,k,gate,r,g,a,v,p=action
    p=sign('source',k['source'],json.loads(p.body)|{'source':source})
    assert gate.execute(r,g,a,v,p,10)=='DENY'

@pytest.mark.parametrize('state',['SKIPPED','MATCH_FOUND','ERROR','EXCLUDED'])
def test_filter(action,state):
    t,k,gate,r,g,a,v,p=action
    v=sign('guard',k['guard'],json.loads(v.body)|{'filters':{'injection':state,'sensitive':'COMPLETE_CLEAR'}})
    assert gate.execute(r,g,a,v,p,10)=='DENY'

def test_wrong_signer(action):
    t,k,gate,r,g,a,v,p=action
    assert gate.execute(r,g,sign('build',k['build'],json.loads(a.body)),v,p,10)=='DENY'

def test_changed_signature(action):
    t,k,gate,r,g,a,v,p=action
    assert gate.execute(r,g,Envelope(a.key_id,a.body,b'\0'*64),v,p,10)=='DENY'

def test_revoked_and_policy_revision(action):
    t,k,gate,r,g,a,v,p=action;t.revoked.add('authority')
    assert gate.execute(r,g,a,v,p,10)=='DENY';t.revoked.clear();t.revision=8
    assert gate.execute(r,g,a,v,p,10)=='DENY'

def test_quarantine_and_audit(action):
    t,k,gate,r,g,a,v,p=action;t.quarantined.add(r['tool_digest']);assert gate.execute(r,g,a,v,p,10)=='DENY'
    t.quarantined.clear();assert gate.execute(r,g,a,v,p,10)=='ALLOW';assert gate.verify_audit()
    with sqlite3.connect(gate.db) as c:c.execute("UPDATE audit SET event='{}' WHERE seq=1")
    assert not gate.verify_audit()

@pytest.fixture(scope='module')
def model():return encode(sample_bundle())
@pytest.fixture
def load(tmp_path,model):
    t,k=trust_fixture();(tmp_path/'model.json').write_bytes(model)
    (tmp_path/'software_inventory.json').write_bytes(b'{}');(tmp_path/'model_lineage.json').write_bytes(b'{}')
    e={'model_name':'m','version':'v1','filename':'model.json','revision':7,'expires':90,'model_sha256':digest(model),'inventory_sha256':digest(b'{}'),'lineage_sha256':digest(b'{}')}
    r,a=approve(k,e);l=SignedCreditLoader(tmp_path,t,e,r,a,10,tmp_path)
    return t,k,e,l,tmp_path

def test_good_model(load):
    t,k,e,l,p=load;assert l.get('m','champion')[1]['sha256']==e['model_sha256']
@pytest.mark.parametrize('file',['model.json','software_inventory.json','model_lineage.json'])
def test_substitutions(load,file):
    t,k,e,l,p=load;(p/file).write_bytes(b'{"changed":1}')
    with pytest.raises(Denied):l.get('m','champion')
def test_symlink(load):
    t,k,e,l,p=load;(p/'model.json').rename(p/'other.json');(p/'model.json').symlink_to(p/'other.json')
    with pytest.raises(Denied):l.get('m','champion')
def test_rotation(load):
    t,k,e,l,p=load;t.revoked.add('build')
    with pytest.raises(Denied):l.get('m','champion')
    l.release,l.approval=approve(k,e,'build-new');l.get('m','champion')
def test_quarantine(load):
    t,k,e,l,p=load;t.quarantined.add(e['model_sha256'])
    with pytest.raises(Denied):l.get('m','champion')
def test_release_expiry(load):
    t,k,e,l,p=load;l.now=90
    with pytest.raises(Denied):l.get('m','champion')
def test_release_scope(load):
    t,k,e,l,p=load
    with pytest.raises(Denied):l.get('other','champion')
    with pytest.raises(Denied):l.get('m','v2')
def test_validation_binding(load):
    t,k,e,l,p=load;l.approval=sign('validation',k['validation'],json.loads(l.approval.body)|{'release_digest':'wrong'})
    with pytest.raises(Denied):l.get('m','champion')
def test_inventory():
    rows=inventory();assert len(rows)==11 and all(r['version'] for r in rows)
    results=match([{'name':'pip','version':'25.2'},{'name':'requests','version':'2.32.0'}]);assert [r['version_match'] for r in results]==[True,False]

def test_old_approval_cannot_authorise_rotated_builder(load):
    t,k,e,l,p=load;l.release,_=approve(k,e,'build-new')
    with pytest.raises(Denied):l.get('m','champion')
