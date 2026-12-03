import pytest
from gcplab_ext.finops_c238.economics import *
from gcplab_ext.finops_c238.run import run

@pytest.mark.parametrize('args',[(1,2,1,0),(1,0,1,2),(-1,0,0,0),(1,0,True,0)])
def test_bad_tokens(args):
    with pytest.raises(ValueError):token_usage(*args)
def test_tokens_disjoint(): assert token_usage(10,3,8,2)==dict(input=7,cached=3,output=6,thought=2)
@pytest.mark.parametrize('usage',[{'input':-1},{'input':1.1},{'input':True},{'unknown':1}])
def test_bad_usage(usage):
    with pytest.raises(ValueError):price(usage)
def test_price():assert price({'input':10,'cached':3,'output':5,'thought':2})==79
@pytest.fixture
def ledger(tmp_path):
    l=Ledger(tmp_path/'x.db',{'a':100,'b':200});yield l;l.db.close()
def test_reservations(ledger):
    assert ledger.admit('x','a','c',70);assert not ledger.admit('y','a','c',31);assert ledger.admit('y','b','c',31)
def test_idempotence(ledger):
    assert ledger.admit('x','a','c',80);assert ledger.admit('x','a','c',80)
    with pytest.raises(ValueError):ledger.admit('x','b','c',80)
def test_unknown_holds(ledger):
    ledger.admit('x','a','c',80);ledger.unknown('x');assert not ledger.admit('y','a','c',30);assert ledger.totals()[0]['held']==80
    assert ledger.settle('x',{'input':10})==20;assert ledger.admit('y','a','c',80)
def test_overrun_recorded(ledger):
    ledger.admit('x','a','c',50);assert ledger.settle('x',{'input':60})==120;assert not ledger.admit('y','a','c',0)
def test_settle_conflict(ledger):
    ledger.admit('x','a','c',50);assert ledger.settle('x',{'input':10})==ledger.settle('x',{'input':10})
    with pytest.raises(ValueError):ledger.settle('x',{'input':11})
def test_outcomes_not_fanout(ledger):
    for i in range(2):ledger.admit(str(i),'a','c',20);ledger.settle(str(i),{'input':5})
    ledger.verify('a','c',True);ledger.verify('a','c',True);assert ledger.totals()[0]==dict(dept='a',cost=20,held=0,verified=1)
    with pytest.raises(ValueError):ledger.verify('a','c',False)
@pytest.mark.parametrize('total',[101,-13,0,1,-1])
def test_allocate(total):assert sum(allocate(total,{'a':3,'b':7,'c':1}).values())==total
def test_reconcile():assert reconcile([{'input':2}],{'input':4,'credit':-1})=={'credit':-1,'input':0}
def test_frontier():
    assert frontier([Arm('a',100,98,100,0,1000),Arm('b',110,98,100,0,1100),Arm('bad',1,99,100,1,100)])==['a']
def test_capacity():assert deployment(30000,20000,60000000,2000,8000,6000)['self_hosted']==180000000
def test_break_even():assert deployment(15000,20000,60000000,2000,8000,6000)['self_hosted']==90000000
def test_npv():assert npv(100,[110],.1)==pytest.approx(0)
def test_negative_payback():assert business_case(100,0,6,30,0,20,10)['simple_payback_years'] is None
def test_energy():assert emissions(1500,250,50,96)['g_total']==425;assert emissions(1500,250,50,0)['g_per_success'] is None
def test_run():
    r=run();assert sum(t['verified'] for t in r['department_totals'])==5;assert r['frontier']==['managed-large','routed-cache'];assert r['invoice_residual']['network_mib']==60;assert r['invoice_residual']['credit']==-500

def test_restart(tmp_path):
    p=tmp_path/'durable.db';a=Ledger(p,{'a':100});a.admit('x','a','c',70);a.unknown('x');a.db.close()
    b=Ledger(p,{'a':100});assert not b.admit('y','a','c',31);assert b.totals()[0]['held']==70;b.db.close()
def test_concurrent_reservation(tmp_path):
    from concurrent.futures import ThreadPoolExecutor
    p=tmp_path/'race.db';Ledger(p,{'a':100}).db.close()
    def reserve(i):
        l=Ledger(p,{'a':100})
        try:return l.admit(str(i),'a',str(i),60)
        finally:l.db.close()
    with ThreadPoolExecutor(max_workers=6) as pool:assert sum(pool.map(reserve,range(6)))==1
