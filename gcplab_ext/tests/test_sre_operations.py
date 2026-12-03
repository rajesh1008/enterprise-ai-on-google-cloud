from gcplab_ext.sre.operations import Queue,retry_decision,process_exit,trace_fixture
import pytest

def test_queue_cap():
    q=Queue(2,1);assert q.admit('a','1',5,0)=='QUEUED';assert q.admit('a','2',5,0)=='TENANT_FULL';assert q.admit('b','3',5,0)=='QUEUED';assert q.admit('c','4',5,0)=='FULL'
def test_expiry():
    q=Queue(2,2);assert q.admit('a','1',0,0)=='EXPIRED';q.admit('a','2',1,0);assert q.drain_one(1)==('a','2','ESCALATE_EXPIRED')
def test_duplicate():
    q=Queue(2,2);q.admit('a','1',5,0);assert q.admit('a','1',5,0)=='DUPLICATE'
@pytest.mark.parametrize('left,now,deadline,wait,outcome,idem,expected',[(2,0,10,1,'transient',True,'RETRY'),(2,0,10,1,'unknown',False,'RECONCILE'),(0,0,10,1,'transient',True,'STOP'),(2,8,10,2,'transient',True,'STOP'),(2,0,10,1,'denied',True,'STOP')])
def test_retry(left,now,deadline,wait,outcome,idem,expected):assert retry_decision(left,now,deadline,wait,outcome,idem)==expected
@pytest.mark.parametrize('fault',['after_refund_commit','after_letter_effect'])
def test_exit(tmp_path,fault):
    r=process_exit(tmp_path,fault);assert r['child_exit']==73;assert r['after']['phase']=='closed';assert r['after']['refund_count']==1;assert len(r['after']['letters'])==1
def test_trace():
    r=trace_fixture();assert r['span_count']==3 and r['recovery_link_matches_intake'] and r['reconcile_parent_matches_recovery']
