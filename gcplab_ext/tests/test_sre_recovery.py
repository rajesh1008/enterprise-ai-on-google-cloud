from gcplab_ext.sre.recovery import Recovery, Denied, Crash, scenario, experiment, burn, alert, FAULTS
import pytest
from fractions import Fraction

@pytest.mark.parametrize('fault',FAULTS)
def test_recovery(tmp_path,fault):
    r=scenario(tmp_path,fault)
    assert r['after']['refund_count']==1 and r['after']['refund_minor_units']==3500
    assert r['stale_refused'] and r['owner']==('A',3)
    assert r['after']==r['final'] or r['final']['audit'][-1]=='failover'
    assert r['final']['phase']==('unknown_letter' if fault=='after_intent' else 'closed')
    assert len(r['final']['letters'])==(0 if fault=='after_intent' else 1)

@pytest.fixture
def ready(tmp_path):
    r=Recovery(tmp_path);r.admit('x',3500,True,'A',1);return r

def test_replay(ready):
    ready.admit('x',3500,True,'A',1);ready.refund('x','A',1);ready.refund('x','A',1);assert ready.summary('x')['refund_count']==1

def test_conflicting_admission(ready):
    with pytest.raises(Denied):ready.admit('x',500,True,'A',1)

def test_unapproved(ready):
    ready.admit('no',3500,False,'A',1)
    with pytest.raises(Denied):ready.refund('no','A',1)
    assert ready.summary('no')['refund_count']==0

def test_invalid_amount(ready):
    with pytest.raises(Denied):ready.admit('no',-1,True,'A',1)

def test_before_refund(ready):
    with pytest.raises(Denied):ready.send_letter('x','A',1)

def test_unknown_no_retry(ready):
    ready.refund('x','A',1)
    with pytest.raises(Crash):ready.send_letter('x','A',1,'after_intent')
    f=ready.failover('A','B',1)
    with pytest.raises(Denied):ready.send_letter('x','B',f)
    with pytest.raises(Denied):ready.reconcile('x','B',f,1)
    assert ready.summary('x')['letters']==[]

def test_wrong_receipt(ready):
    ready.refund('x','A',1)
    with pytest.raises(Crash):ready.send_letter('x','A',1,'after_letter_effect')
    with pytest.raises(Denied):ready.reconcile('x','A',1,2)
    ready.reconcile('x','A',1,1);ready.reconcile('x','A',1,1)
    assert ready.summary('x')['phase']=='closed'

def test_stale_failback(ready):
    ready.failover('A','B',1);ready.failover('B','A',2)
    with pytest.raises(Denied):ready.refund('x','A',1)

def test_burn():assert burn(20,1000,.999)==20
@pytest.mark.parametrize('bad,total,target',[(0,0,.999),(4,3,.999),(1,100,1),(-1,100,.99)])
def test_invalid_burn(bad,total,target):
    with pytest.raises(ValueError):burn(bad,total,target)

def test_receipt():
    r=experiment();assert r['backup']['integrity']=='ok' and r['backup']['missing_acknowledged_ids']==['c2'];assert r['burn']=={'fast':'PAGE_FAST','slow':'PAGE_SLOW','missing':'INSUFFICIENT_DATA'}
