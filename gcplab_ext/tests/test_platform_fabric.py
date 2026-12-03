from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
import pytest
from gcplab_ext.platform.fabric import Fabric, Denied, Principal, DEPARTMENTS, fixture, principal, request

@pytest.fixture
def f(tmp_path): return fixture(tmp_path/'platform.sqlite')

def submit(f,tenant='retail',rid='r1',**kw):return f.attempt(principal(tenant),request(tenant,rid,**kw),1)

@pytest.mark.parametrize('tenant', DEPARTMENTS)
def test_tenant_read_isolation(f,tenant):
    for store in ('data','memory','retrieval'):
        assert f.read(principal(tenant),tenant,tenant+'-agent','v1',store,'same-case','service',1)==tenant+'-'+store
        other=next(t for t in DEPARTMENTS if t!=tenant)
        with pytest.raises(Denied):f.read(principal(tenant),other,other+'-agent','v1',store,'same-case','service',1)

@pytest.mark.parametrize('change',[{'version':'v2'},{'purpose':'marketing'},{'agent':'finance-agent'},{'resource':'unknown'},{'kind':'http'},{'max_units':0},{'max_units':-1},{'max_units':1001},{'max_units':True},{'capability':'unknown'},{'contract':'v2'}])
def test_invalid_plan(f,change):
    with pytest.raises(Denied):submit(f,**change)
    assert f.accounting('retail')==dict(spent=0,reserved=0,outstanding=0)

def test_spoofed_tenant_and_denial_evidence(f):
    with pytest.raises(Denied):f.attempt(principal('retail'),request('finance'),1)
    assert f.records('retail')[-1]['event']=='deny'
    assert not any(x['event']=='deny' for x in f.records('finance'))

@pytest.mark.parametrize('p',[Principal('absent',100),principal('retail',1),{'subject':'retail-principal','expires':100}])
def test_bad_identity(f,p):
    with pytest.raises(Denied):f.attempt(p,request('retail'),1)

@pytest.mark.parametrize('kind,cap',[('model','reason'),('mcp','read-case'),('a2a','review')])
def test_typed_route(f,kind,cap):
    assert submit(f,kind=kind,capability=cap)['route']==f'retail-{kind}-primary'

def test_idempotent_admission(f):
    a=submit(f); b=submit(f); assert a['seq']==b['seq']; assert f.accounting('retail')['reserved']==20
    with pytest.raises(Denied):submit(f,max_units=11)

def test_quota_isolated(f):
    for i in range(3):submit(f,rid=str(i))
    with pytest.raises(Denied,match='quota'):submit(f,rid='four')
    assert submit(f,'finance')['state']=='queued'

def test_budget_reserved_before_admission(f):
    submit(f,max_units=40)
    with pytest.raises(Denied,match='budget'):submit(f,rid='another',max_units=11)
    assert f.accounting('retail')['reserved']==80

def test_concurrent_budget(f):
    def attempt(i):
        try:submit(f,rid=str(i),max_units=30);return True
        except Denied:return False
    with ThreadPoolExecutor(max_workers=8) as e: result=list(e.map(attempt,range(8)))
    assert sum(result)==1
    assert f.accounting('retail')==dict(spent=0,reserved=60,outstanding=1)

def test_concurrent_duplicate(f):
    with ThreadPoolExecutor(max_workers=8) as e: result=list(e.map(lambda _:submit(f)['seq'],range(8)))
    assert len(set(result))==1 and f.accounting('retail')['reserved']==20

def test_round_robin(f):
    for t in DEPARTMENTS:
        for i in range(3):submit(f,t,str(i))
    order=[f.dispatch(2)['tenant'] for _ in range(18)]
    assert order==sorted(DEPARTMENTS)*3 and f.dispatch(2) is None

def test_fairness_noisy_neighbour(f):
    for i in range(3):submit(f,'retail',str(i))
    submit(f,'service')
    assert [f.dispatch(2)['tenant'] for _ in range(4)]==['retail','service','retail','retail']

def test_settle_chargeback(f):
    submit(f); f.dispatch(2)
    assert f.settle('retail','r1',7,{'result':1})==14
    assert f.settle('retail','r1',7,{'result':1})==14
    assert f.accounting('retail')==dict(spent=14,reserved=0,outstanding=0)
    assert f.accounting('finance')==dict(spent=0,reserved=0,outstanding=0)
    with pytest.raises(Denied):f.settle('retail','r1',6,{'result':1})
    assert f.deliver(principal('retail'),'retail','r1',{'result':1},3)=={'result':1}
    with pytest.raises(Denied):f.deliver(principal('retail'),'retail','r1',{'result':2},3)

def test_cross_tenant_same_id(f):
    submit(f,'retail'); submit(f,'finance'); j=f.dispatch(2); assert j['tenant']=='finance'
    f.settle('finance','r1',5,'finance answer')
    with pytest.raises(Denied):f.deliver(principal('retail'),'finance','r1','finance answer',3)
    with pytest.raises(Denied):f.deliver(principal('retail'),'retail','r1','finance answer',3)

def test_unknown_holds_reservation(f):
    submit(f,max_units=45); f.dispatch(2); f.mark_unknown('retail','r1')
    assert f.accounting('retail')['reserved']==90
    with pytest.raises(Denied):submit(f,rid='retry-as-new',max_units=6)
    f.settle('retail','r1',8,'reconciled'); assert f.accounting('retail')['spent']==16

def test_revocation_at_dispatch(f):
    submit(f); f.revoke_release('retail','retail-agent','v1')
    assert f.dispatch(2) is None and f.accounting('retail')['reserved']==0

def test_revocation_after_execution(f):
    submit(f); f.dispatch(2); f.revoke_release('retail','retail-agent','v1')
    f.settle('retail','r1',4,'result')
    with pytest.raises(Denied):f.deliver(principal('retail'),'retail','r1','result',3)
    assert f.accounting('retail')['spent']==8

def test_expired_at_dispatch(f):
    f.admit(principal('retail',2),request('retail'),1);assert f.dispatch(2) is None
    assert f.accounting('retail')['reserved']==0

def test_expired_at_delivery(f):
    f.admit(principal('retail',3),request('retail'),1);f.dispatch(2);f.settle('retail','r1',3,'result')
    with pytest.raises(Denied):f.deliver(principal('retail'),'retail','r1','result',3)

def test_route_withdrawal_and_explicit_new_request(f):
    submit(f); f.withdraw_route('retail','retail-model-primary')
    assert f.dispatch(2) is None
    with pytest.raises(Denied):submit(f)
    assert submit(f,rid='new')['route']=='retail-model-backup'
    assert f.accounting('retail')['reserved']==30

def test_overrun_is_recorded_not_erased(f):
    submit(f,max_units=4); f.dispatch(2); f.settle('retail','r1',6,'result')
    assert f.accounting('retail')['spent']==12
    with pytest.raises(Denied):submit(f,rid='new')
    with pytest.raises(Denied):f.deliver(principal('retail'),'retail','r1','result',3)

def test_offboarding_pending_and_unknown(f):
    submit(f,rid='running');submit(f,rid='queued');f.dispatch(2);f.mark_unknown('retail','running')
    f.offboard('retail');assert f.accounting('retail')['reserved']==20 and f.dispatch(2) is None
    with pytest.raises(Denied):submit(f,rid='new')
    with pytest.raises(Denied):f.read(principal('retail'),'retail','retail-agent','v1','memory','same-case','service',3)
    f.settle('retail','running',4,'late');assert f.accounting('retail')['spent']==8
    with pytest.raises(Denied):f.deliver(principal('retail'),'retail','running','late',3)
    with pytest.raises(Denied):f.onboard('retail',100,3,'newowner')

def test_staging_gate(tmp_path):
    f=Fabric(tmp_path/'db'); f.onboard('test',100,3,'owner')
    with pytest.raises(Denied):f.activate('test')
    with pytest.raises(Denied):f.register('test','agent','v1','owner','service','failed',{'schema':1})

def test_immutable_release_and_principal(f):
    with pytest.raises(Denied):f.register('retail','retail-agent','v1','new','service','fixture-pass',{'schema':2})
    with pytest.raises(Denied):f.bind('finance','retail-principal','finance-agent')

def test_durable_reopen(f):
    submit(f); f2=Fabric(f.path);assert f2.accounting('retail')['reserved']==20
    assert f2.dispatch(2)['request_id']=='r1'
    f2.settle('retail','r1',5,'output');assert f.accounting('retail')['spent']==10

def test_denied_read_wrong_purpose(f):
    with pytest.raises(Denied):f.read(principal('retail'),'retail','retail-agent','v1','retrieval','same-case','other',1)
