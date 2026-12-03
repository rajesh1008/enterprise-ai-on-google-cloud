import copy
import pytest
from gcplab_ext.enterprise_c241.lab import *
@pytest.fixture
def env(tmp_path):
    c=init_connector(tmp_path/'connector.db');s=Sink(tmp_path/'sink.db');w=Workspace(tmp_path/'intents.db',c,s);return c,s,w,tmp_path

def test_persist(env):
    c,s,w,p=env;assert Connector(p/'connector.db').cite(identity('alice'),'refund',1)==c.cite(identity('alice'),'refund',1)
def test_tenant(env):
    c,*_=env;assert c.cite(identity('alice','other'),'refund',1)[0]['text']=='refund foreign'
def test_gap(env):
    c,*_=env
    with pytest.raises(Denied):c.apply(page(3,[]))
def test_page_replay(env):
    c,*_=env;p=page(2,[]);assert c.apply(p)=='applied';assert c.apply(p)=='replay'
def test_conflict_page(env):
    c,*_=env;c.apply(page(2,[]))
    with pytest.raises(Denied):c.apply(page(2,[event('bank','doc','x',1,body='x',readers=[])]))
def test_tombstone(env):
    c,*_=env;c.apply(page(2,[event('bank','doc','policy',2,True,body='',readers=[])]));c.apply(page(3,[event('bank','doc','policy',1,body='refund 35',readers=['g:ops'])]));assert c.cite(identity('alice'),'refund',1)==[]
def test_atomic_page(env):
    c,*_=env
    with pytest.raises(Denied):c.apply(page(2,[event('bank','doc','policy',2,True,body='',readers=[]),event('other','doc','x',1,body='bad',readers=[])]))
    assert c.cite(identity('alice'),'refund',1);assert c.apply(page(2,[]))=='applied'
def test_revision_collision(env):
    c,*_=env
    with pytest.raises(Denied):c.apply(page(2,[event('bank','doc','policy',1,body='changed',readers=[])]))
def test_forged_event(env):
    c,*_=env;p=page(2,[]);p['payload']['seq']=3
    with pytest.raises(Denied):c.apply(p)
def test_group_revoke(env):
    c,*_=env;r=request(c);c.apply(page(2,[event('bank','group','ops',2,members=['alice'])]))
    with pytest.raises(Denied):c.check_delivery(identity('alice'),r,1)
def test_destination_revoke(env):
    c,*_=env;r=request(c);c.apply(page(2,[event('bank','destination','mail',2,writers=[],recipients=['bob'])]))
    with pytest.raises(Denied):c.check_delivery(identity('alice'),r,1)
@pytest.mark.parametrize('mutation',['actor','body','recipient','citation','destination'])
def test_altered_delivery(env,mutation):
    c,*_=env;r=request(c)
    if mutation=='actor':r['actor']='bob'
    elif mutation=='body':r['body']='changed'
    elif mutation=='recipient':r['recipients']=['alice']
    elif mutation=='citation':r['citations'][0]['rev']=0
    else:r['destination']='foreign'
    with pytest.raises(Denied):c.check_delivery(identity('alice'),r,1)
def test_expired_identity(env):
    c,*_=env
    with pytest.raises(Denied):c.check_delivery(identity('alice',exp=1),request(c),1)
def test_durable_replay(env):
    c,s,w,p=env;r=request(c);a=approval(r);assert w.send(identity('alice'),r,a)=='COMMITTED';assert Workspace(p/'intents.db',c,s).send(identity('alice'),r,a)=='COMMITTED';assert s.evidence(r)['payload']['total']==1
@pytest.mark.parametrize('boundary,expected,count',[('before','UNKNOWN',0),('after','COMMITTED',1)])
def test_unknown(env,boundary,expected,count):
    c,s,w,p=env;r=request(c);a=approval(r)
    with pytest.raises(Unknown):w.send(identity('alice'),r,a,fail=boundary)
    w=Workspace(p/'intents.db',c,s);assert w.send(identity('alice'),r,a)=='UNKNOWN';assert w.reconcile(r,s.evidence(r))==expected;assert s.evidence(r)['payload']['total']==count

def test_revoked_approval(env):
    c,s,w,p=env;r=request(c);a=approval(r);w.revoke(a)
    with pytest.raises(Denied):Workspace(p/'intents.db',c,s).send(identity('alice'),r,a)
def test_wrong_receipt(env):
    c,s,w,p=env;r=request(c)
    with pytest.raises(Unknown):w.send(identity('alice'),r,approval(r),fail='before')
    with pytest.raises(Denied):w.reconcile(r,s.evidence(request(c,'other')))
def test_duplicate_effect_held(env):
    c,s,w,p=env;r=request(c)
    with pytest.raises(Unknown):w.send(identity('alice'),r,approval(r),fail='after')
    s.send(r);assert w.reconcile(r,s.evidence(r))=='UNKNOWN'
def test_static_good():assert validate_infra(good_infra())==digest(good_infra())
@pytest.mark.parametrize('key,value',[('location','US'),('retention_days',0),('uniform_bucket_level_access',False),('unknown',True)])
def test_static_bad(key,value):
    c=good_infra();c[key]=value
    with pytest.raises(Denied):validate_infra(c)
def test_inventory():assert len(inventory())==3 and all(len(x['metadata_sha256'])==64 for x in inventory())
def template():return dict(department='ops',version=2,actions=['read','draft'],external_send=False)
def test_template():
    t=template();assert promote(t,sign('publisher',dict(digest=digest(t),department='ops',version=2)),'ops',1)==digest(t)
def test_template_scope():
    t=template();a=sign('publisher',dict(digest=digest(t),department='ops',version=2))
    with pytest.raises(Denied):promote(t,a,'other',1)
def test_template_no_send():
    t=template();t['external_send']=True
    with pytest.raises(Denied):promote(t,sign('publisher',dict(digest=digest(t),department='ops',version=2)),'ops',1)
@pytest.mark.parametrize('candidate,mode,decision,result',[(BASE,'approved','HOLD','FAIL'),(BAD,'approved','HOLD','FAIL'),(FIX,'approved','ACCEPT','PASS'),(FIX,'revoked','HOLD','PASS'),(FIX,'stale','HOLD','PASS'),(FIX,'tampered','HOLD','PASS'),(FIX,'unapproved','HOLD','PASS')])
def test_repo(candidate,mode,decision,result):
    r=repo_experiment(candidate,mode);assert r['decision']==decision and r['record']['result']==result
    assert r['main_after']==(r['record']['head'] if decision=='ACCEPT' else r['main_before'])

def test_concurrent_send(env):
    from concurrent.futures import ThreadPoolExecutor
    c,s,w,p=env;r=request(c);a=approval(r)
    with ThreadPoolExecutor(max_workers=6) as pool: states=list(pool.map(lambda _:w.send(identity('alice'),r,a),range(6)))
    assert 'COMMITTED' in states and set(states)<= {'COMMITTED','UNKNOWN'} and s.evidence(r)['payload']['total']==1
