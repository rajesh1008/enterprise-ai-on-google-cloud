import pytest
from gcplab_ext.sre.restore import Journal, Sink, assessment, stale_race, interrupted_transaction, restore_fixture
from gcplab_ext.sre.recovery import Denied
from gcplab_ext.sre.durable_queue import DurableQueue
from gcplab_ext.sre.run_restore import metric_fixture,queue_fixture

def test_restore(tmp_path):
    x=restore_fixture(tmp_path);assert x['initial']['missing_acknowledged_ids']==['case-3'];assert x['initial']['missing_minor_units']==3500;assert x['initial']['incident_to_last_recovered_logical_ms']==1500;assert x['initial']['missing_ack_span_logical_ms']==1000;assert not x['initial']['accept'];assert x['reconciled']['accept'] and x['failback']['accept'] and x['replica_matches'];assert x['total_minor_units']==14000

def test_divergence(tmp_path):
    a=Journal(tmp_path/'a');b=Journal(tmp_path/'b');a.append('x',1,1);b.append('x',2,1)
    with pytest.raises(Denied):b.apply(a.rows())
    with pytest.raises(Denied):assessment(b.rows(),a.rows(),2)

def test_tamper(tmp_path):
    a=Journal(tmp_path/'a');r=a.append('x',1,1);b=Journal(tmp_path/'b')
    with pytest.raises(Denied):b.apply([r[:2]+(2,)+r[3:]])
    assert not b.rows()

def test_gap(tmp_path):
    a=Journal(tmp_path/'a');a.append('x',1,1);a.append('y',1,2);b=Journal(tmp_path/'b')
    with pytest.raises(Denied):b.apply(a.rows()[1:])

def test_regression(tmp_path):
    a=Journal(tmp_path/'a');a.append('x',1,1)
    with pytest.raises(Denied):a.apply([])

def test_ack_unknown(tmp_path):
    a=Journal(tmp_path/'a');a.append('x',1,1);assert not assessment(a.rows(),[],2)['accept']

def test_clock(tmp_path):
    a=Journal(tmp_path/'a');a.append('x',1,2)
    with pytest.raises(Denied):a.append('y',1,1)
    with pytest.raises(Denied):assessment(a.rows(),a.rows(),1)

def test_replay(tmp_path):
    a=Journal(tmp_path/'a');assert a.append('x',1,1)==a.append('x',1,1)
    with pytest.raises(Denied):a.append('x',2,1)

def test_empty_restore(tmp_path):
    a=Journal(tmp_path/'a');a.append('x',1,1);r=assessment([],a.rows(),2);assert r['incident_to_last_recovered_logical_ms'] is None and not r['accept']

def test_race(tmp_path):
    r=stale_race(tmp_path/'sink');assert r['old_worker']=='DENIED' and r['new_receipt']==r['replay_receipt'];assert len(r['effects'])==1 and r['failback_epoch']==3

def test_sink_conflict(tmp_path):
    s=Sink(tmp_path/'s');s.effect('A',1,'x',1)
    with pytest.raises(Denied):s.effect('A',1,'x',2)
    with pytest.raises(Denied):s.effect('B',1,'x',1)

def test_sink_old_promotion(tmp_path):
    s=Sink(tmp_path/'s');s.promote('A','B',1)
    with pytest.raises(Denied):s.promote('A','B',1)

def test_actual_kill(tmp_path):
    r=interrupted_transaction(tmp_path/'kill');assert r['exit']!=0;assert r['after_kill_counts']==[0,0] and r['after_recovery_counts']==[1,1] and r['integrity']=='ok'

def test_queue_capacity(tmp_path):
    r=queue_fixture(tmp_path/'q');assert r['overflow']=='FULL';assert r['before_probe']=={'done':6,'failed':2,'queued':4};assert r['final']=={'done':10,'failed':2}

def test_tenant_cap(tmp_path):
    q=DurableQueue(tmp_path/'q',4,1);assert q.admit('a','t','x',10,0)=='QUEUED';assert q.admit('b','t','y',10,0)=='TENANT_FULL'

def test_queue_replay(tmp_path):
    q=DurableQueue(tmp_path/'q');assert q.admit('a','t','x',10,0)=='QUEUED';assert q.admit('a','t','x',10,0)=='REPLAY';assert q.admit('a','t','y',10,0)=='CONFLICT'

def test_queue_expiry(tmp_path):
    q=DurableQueue(tmp_path/'q');q.admit('a','t','x',10,0);assert q.claim(10) is None and q.counts()=={'expired':1}

def test_quarantine(tmp_path):
    q=DurableQueue(tmp_path/'q');q.admit('a','t','x',10,0);r=q.claim(0);q=DurableQueue(tmp_path/'q');assert q.quarantine_after_restart()==1 and q.claim(1) is None
    with pytest.raises(Denied):q.finish(*r,'ok',1)

def test_unknown_holds_slot(tmp_path):
    q=DurableQueue(tmp_path/'q',slots=1);q.admit('a','t','x',100,0);q.admit('b','t','x',100,0);q.admit('c','t','y',100,0);q.finish(*q.claim(0),'unknown',1);assert q.claim(2)[0]=='c'

def test_breaker_single_probe(tmp_path):
    q=DurableQueue(tmp_path/'q',threshold=1);[q.admit(str(i),str(i),'x',100,0) for i in range(4)];q.finish(*q.claim(0),'definite_failure',1);assert q.claim(10) is None;probe=q.claim(11);assert q.claim(11) is None;q.finish(*probe,'ok',11);assert q.claim(12)

def test_late_success_not_close(tmp_path):
    q=DurableQueue(tmp_path/'q',threshold=1);[q.admit(str(i),str(i),'x',100,0) for i in range(3)];a=q.claim(0);b=q.claim(0);q.finish(*a,'definite_failure',1);q.finish(*b,'ok',2);assert q.claim(3) is None

def test_config_mismatch(tmp_path):
    DurableQueue(tmp_path/'q');
    with pytest.raises(Denied):DurableQueue(tmp_path/'q',capacity=13)

def test_metrics():
    m=metric_fixture()['metrics'];assert m['raw']['points']==120 and m['bounded']['points']==6;assert m['raw']['sum']==m['bounded']['sum']==120;assert not m['bounded']['case_id_exported']
