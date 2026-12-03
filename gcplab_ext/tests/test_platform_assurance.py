from dataclasses import replace, asdict
from copy import deepcopy
from concurrent.futures import ProcessPoolExecutor
import pytest
from gcplab_ext.platform.assurance import (Assurance, Denied, fixture_keys, make_fixture,
    fixture_call, grant_id, meter, signed, verified, digest, ROUTES, allocate_shared, deficit_schedule)

@pytest.fixture
def f(tmp_path):return make_fixture(tmp_path/'lab.db')

def admit(f,c,now=1):return f.admit(c,grant_id(c),c.actor,now)
def image(c):return digest([c.tenant,c.agent,'image'])

def dispatch(f,c):
    admit(f,c);fence=f.claim(c.tenant,c.id,'w1',2,10);return f.prepare_send(c.tenant,c.id,'w1',fence,3,image(c))

def test_six_departments_two_agents(f):
    with f.tx() as c:
        assert c.execute('select count(*) from tenant where state="active"').fetchone()[0]==6
        assert c.execute('select count(*) from release').fetchone()[0]==12
        assert c.execute('select count(*) from grant_record').fetchone()[0]==18

@pytest.mark.parametrize('route',['model','mcp','a2a'])
def test_contract_dispatch(f,route):
    c=fixture_call(route=route);out=dispatch(f,c)
    assert (out['endpoint'],out['version'],out['audience'],out['operation'])==(ROUTES[route].endpoint,c.version,c.audience,c.operation)
    assert out['request_digest']==digest(asdict(c))
    assert f.reconcile(meter(c,5,{'ok':1}))==5*ROUTES[route].price
    assert f.deliver(c.tenant,c.id,grant_id(c),c.actor,meter(c,5,{'ok':1}),{'ok':1},4)=={'ok':1}

@pytest.mark.parametrize('field,value',[('tenant','finance'),('agent','reviewer'),('release','r2'),('actor','other-worker'),('subject','foreign'),('purpose','marketing'),('resource','case-2'),('route','a2a'),('version','v99'),('operation','write'),('audience','foreign-cell'),('units',21),('units',True)])
def test_scope_rejected(f,field,value):
    c=fixture_call()
    with pytest.raises(Denied):f.admit(replace(c,**{field:value}),grant_id(c),c.actor,1)

def test_identity_not_request(f):
    c=fixture_call()
    with pytest.raises(Denied,match='actor'):f.admit(c,grant_id(c),'wrong-authenticated-actor',1)

def test_expired_grant(f):
    with pytest.raises(Denied,match='expired'):admit(f,fixture_call(),500)

def test_bad_signature():
    rk,gk,mk=fixture_keys();doc=signed(rk,'release-v1',{'a':1});doc['payload']['a']=2
    with pytest.raises(Denied):verified(rk.public_key(),'release-v1',doc)

def test_domain_separation():
    rk,_,_=fixture_keys();doc=signed(rk,'release-v1',{'a':1})
    with pytest.raises(Denied):verified(rk.public_key(),'delegation-v1',doc)

def test_issuer_separation():
    rk,gk,_=fixture_keys();doc=signed(rk,'release-v1',{'a':1})
    with pytest.raises(Denied):verified(gk.public_key(),'release-v1',doc)

def test_release_immutable(f):
    rk,_,_=fixture_keys()
    with f.tx() as db:env=__import__('json').loads(db.execute('select envelope from release limit 1').fetchone()[0])
    env['payload']['image']='0'*64
    with pytest.raises(Denied,match='immutable'):f.register(signed(rk,'release-v1',env['payload']))

def test_failed_eval(f):
    rk,_,_=fixture_keys()
    with f.tx() as db:env=__import__('json').loads(db.execute('select envelope from release limit 1').fetchone()[0])
    env['payload'].update(version='r2',**{'pass':False})
    with pytest.raises(Denied):f.register(signed(rk,'release-v1',env['payload']))

def test_golden_path_incomplete(f):
    f.stage('new',1,10,1,1);f.open_period('new','P1',10)
    with pytest.raises(Denied):f.activate('new',['assistant'],0)

def test_golden_path_missing_route(f):
    rk,gk,_=fixture_keys();f.stage('new',1,10,1,1);f.open_period('new','P1',10)
    f.register(signed(rk,'release-v1',{'tenant':'new','agent':'assistant','version':'r1','image':'1'*64,'evaluation':'2'*64,'policy':'3'*64,'routes':['model'],'route_digests':{'model':digest(asdict(ROUTES['model']))},'pass':True,'expires':100}))
    with pytest.raises(Denied,match='unbound'):f.activate('new',['assistant'],0)

def test_idempotency_conflict(f):
    c=fixture_call();assert admit(f,c)==admit(f,c)
    with pytest.raises(Denied):admit(f,replace(c,units=11))

def test_per_route_quota(f):
    for i in range(2):admit(f,fixture_call(id=str(i)))
    with pytest.raises(Denied,match='capacity'):admit(f,fixture_call(id='3'))
    admit(f,fixture_call(id='3',route='mcp'))

def test_weighted_unit_quota(f):
    admit(f,fixture_call(id='a',units=20));admit(f,fixture_call(id='b',units=20,route='mcp'))
    with pytest.raises(Denied,match='capacity'):admit(f,fixture_call(id='c',route='a2a',units=1))

def test_budget(f):
    f.open_period('retail','low',19)
    with pytest.raises(Denied,match='budget'):admit(f,fixture_call(period='low'))

def test_reclaim_and_stale_worker(f):
    c=fixture_call();admit(f,c);old=f.claim(c.tenant,c.id,'w1',2,3)
    with pytest.raises(Denied):f.claim(c.tenant,c.id,'w2',4,3)
    new=f.claim(c.tenant,c.id,'w2',5,3);assert new==old+1
    with pytest.raises(Denied):f.prepare_send(c.tenant,c.id,'w1',old,5,image(c))
    assert f.prepare_send(c.tenant,c.id,'w2',new,6,image(c))['fence']==new

def _claim(path,worker):
    rk,gk,mk=fixture_keys();a=Assurance(path,rk.public_key(),gk.public_key(),mk.public_key())
    try:return a.claim('retail','j1',worker,2,10)
    except Denied:return None

def test_separate_process_claim(f):
    admit(f,fixture_call())
    with ProcessPoolExecutor(max_workers=4) as pool:
        results=list(pool.map(_claim,[f.path]*4,['a','b','c','d']))
    assert results.count(1)==1 and results.count(None)==3

def test_cancel_before_send_releases(f):
    c=fixture_call();admit(f,c);f.claim(c.tenant,c.id,'w1',2,10)
    assert f.cancel(c.tenant,c.id)=='cancelled';assert f.totals(c.tenant,c.period)=={'spent':0,'reserved':0}

def test_cancel_after_send_retains_reserve(f):
    c=fixture_call();dispatch(f,c);assert f.cancel(c.tenant,c.id)=='unknown';assert f.totals(c.tenant,c.period)['reserved']==20
    r=meter(c,4,'x');assert f.reconcile(r)==8
    with pytest.raises(Denied,match='cancelled'):f.deliver(c.tenant,c.id,grant_id(c),c.actor,r,'x',4)

def test_expire_after_send_no_reclaim(f):
    c=fixture_call();dispatch(f,c);f.expire(c.tenant,c.id,12)
    with pytest.raises(Denied):f.claim(c.tenant,c.id,'w2',13,10)
    assert f.totals(c.tenant,c.period)['reserved']==20

def test_revocation_before_send(f):
    c=fixture_call();admit(f,c);token=f.claim(c.tenant,c.id,'w1',2,10);f.revoke(grant_id(c))
    with pytest.raises(Denied):f.prepare_send(c.tenant,c.id,'w1',token,3,image(c))

def test_revocation_after_send_reconciles_not_delivers(f):
    c=fixture_call();dispatch(f,c);f.revoke(grant_id(c));r=meter(c,4,'result')
    assert f.reconcile(r)==8
    with pytest.raises(Denied):f.deliver(c.tenant,c.id,grant_id(c),c.actor,r,'result',4)

def test_tampered_output(f):
    c=fixture_call();dispatch(f,c);r=meter(c,4,'result');f.reconcile(r)
    with pytest.raises(Denied):f.deliver(c.tenant,c.id,grant_id(c),c.actor,r,'altered',4)

def test_meter_idempotency(f):
    c=fixture_call();dispatch(f,c);r=meter(c,4,'result');assert f.reconcile(r)==f.reconcile(r)==8
    with pytest.raises(Denied,match='conflicting'):f.reconcile(meter(c,5,'result'))

def test_meter_wrong_period(f):
    c=fixture_call();dispatch(f,c)
    with pytest.raises(Denied):f.reconcile(meter(replace(c,period='P2'),4,'result'))

def test_meter_wrong_signer(f):
    c=fixture_call();dispatch(f,c);rk,_,_=fixture_keys()
    with pytest.raises(Denied):f.reconcile(signed(rk,'meter-v1',meter(c,4,'r')['payload']))

def test_retirement_financial_obligation(f):
    c=fixture_call();dispatch(f,c);admit(f,fixture_call(id='queued',route='mcp'));f.retire(c.tenant)
    assert f.totals(c.tenant,c.period)['reserved']==20
    assert f.reconcile(meter(c,4,'r'))==8
    with pytest.raises(Denied):admit(f,fixture_call(id='new'))

def test_period_rollover(f):
    c=fixture_call();dispatch(f,c);f.close_period(c.tenant,'P1');f.open_period(c.tenant,'P2',500)
    with pytest.raises(Denied,match='period'):admit(f,fixture_call(id='old'))
    admit(f,fixture_call(id='new',period='P2',route='mcp'))
    assert f.totals(c.tenant,'P1')=={'spent':0,'reserved':20}
    assert f.reconcile(meter(c,7,'r'))==14
    assert f.totals(c.tenant,'P1')=={'spent':14,'reserved':0}
    assert f.totals(c.tenant,'P2')=={'spent':0,'reserved':30}

def test_overrun_suspends(f):
    c=fixture_call();dispatch(f,c);assert f.reconcile(meter(c,11,'r'))==22
    with pytest.raises(Denied):admit(f,fixture_call(id='new'))

@pytest.mark.parametrize('total',[101,-101,0,1,2,9999])
def test_shared_cost_exact(total):
    v=allocate_shared(total,{'a':1,'b':2,'c':0,'d':3});assert sum(v.values())==total and v['c']==0

def test_allocation_tie():assert allocate_shared(1,{'b':1,'a':1})=={'b':0,'a':1}

def test_invalid_allocation():
    with pytest.raises(Denied):allocate_shared(1,{'a':0})

def test_drr_capacity_prefix():
    q={'a':[(str(i),3) for i in range(100)],'b':[(str(i),5) for i in range(100)]}
    out=deficit_schedule(q,{'a':1,'b':2},10);prefix=out[:60]
    a=sum(c for t,_,c in prefix if t=='a');b=sum(c for t,_,c in prefix if t=='b')
    assert abs(b-2*a)<=30 and len(out)==200

def test_drr_large_job_progress():assert deficit_schedule({'a':[('large',100)],'b':[('small',1)]},{'a':1,'b':1})==[('b','small',1),('a','large',100)]


def test_wrong_workload_digest(f):
    c=fixture_call();admit(f,c);token=f.claim(c.tenant,c.id,'w1',2,10)
    with pytest.raises(Denied,match='workload digest'):f.prepare_send(c.tenant,c.id,'w1',token,3,'0'*64)
    assert f.prepare_send(c.tenant,c.id,'w1',token,3,image(c))['fence']==token

def test_mutated_route(f,monkeypatch):
    c=fixture_call();admit(f,c);token=f.claim(c.tenant,c.id,'w1',2,10)
    monkeypatch.setitem(ROUTES,'model',replace(ROUTES['model'],endpoint='local:other'))
    with pytest.raises(Denied):f.prepare_send(c.tenant,c.id,'w1',token,3,image(c))
