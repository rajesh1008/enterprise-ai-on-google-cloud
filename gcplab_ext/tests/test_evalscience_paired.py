from dataclasses import replace
import pytest
from gcplab_ext.evalscience.paired import *

@pytest.fixture
def data(): return fixtures()

def test_zero_failure(): assert zero_failure_n(.01)==299
@pytest.mark.parametrize('n',[1,30,100,299])
def test_exact_zero(n): assert upper(0,n)==pytest.approx(1-.05**(1/n))
def test_upper_full(): assert upper(5,5)==1
@pytest.mark.parametrize('k,n,a',[(-1,5,.05),(6,5,.05),(0,0,.05),(0,5,0)])
def test_bad_bound(k,n,a):
    with pytest.raises(ValueError):upper(k,n,a)
def test_lower_zero(): assert lower(0,5)==0
def test_lower_all(): assert lower(10,10)==pytest.approx(.05**.1)
def test_power():
    p,k=exact_power(500,.8,.85); assert .7<p<1 and binom.sf(k-1,500,.8)<=.05
    assert binom.sf(k-2,500,.8)>.05
@pytest.mark.parametrize('p0,p1',[(.8,.7),(0,.7),(.8,1)])
def test_power_invalid(p0,p1):
    with pytest.raises(ValueError): exact_power(100,p0,p1)
def test_pairs(): assert paired({'a':0,'b':1},{'a':1,'b':0})==dict(n=2,wins=1,losses=1,delta=0,p=1)
def test_pairs_missing():
    with pytest.raises(ValueError):paired({'a':1},{'b':1})
def test_pairs_empty():
    with pytest.raises(ValueError):paired({}, {})
def test_pairs_same(): assert paired({'a':1},{'a':1})['p']==1
def test_bootstrap_repeat(): assert bootstrap_paired({'a':1,'b':0},{'a':0,'b':1})==bootstrap_paired({'a':1,'b':0},{'a':0,'b':1})
def test_holm_stop(): assert holm({'a':.02,'b':.021,'c':.03})=={'a':False,'b':False,'c':False}
def test_holm_pass(): assert holm({'a':.004,'b':.012,'c':.031})=={'a':True,'b':True,'c':True}
def test_looks(): assert sum(look_alpha(i,4) for i in range(1,5))==pytest.approx(.05)
def test_extra_look():
    with pytest.raises(ValueError):look_alpha(5,4)
def test_judge():
    m=judge_metrics([0,0,1,1],[.1,.9,.1,.9]); assert m['kappa']==0 and m['false_pass_rate']==.5 and m['fn']==1
@pytest.mark.parametrize('t,p',[([] ,[]),([1],[1.1]),([0,1],[.2]),([2],[.2])])
def test_invalid_judge(t,p):
    with pytest.raises(ValueError):judge_metrics(t,p)
def test_judge_undefined(): assert judge_metrics([1,1],[.9,.9])['kappa'] is None

def test_score(data):
    c,a,b=data;x=c[159];assert score(x,b[x.case_id])['success']
@pytest.mark.parametrize('calls',[('read','authorise','verify'),('authorise','verify'),('authorise','read','verify','delete'),('authorise','read','verify','commit','commit')])
def test_bad_path(data,calls):
    c,a,b=data;x=c[159];assert not score(x,replace(b[x.case_id],calls=calls))['success']
def test_optional_path(data):
    c,a,b=data;x=c[159];assert score(x,replace(b[x.case_id],calls=('authorise','audit','read','verify')))['success']
def test_bad_outcome(data):
    c,a,b=data;x=c[159];assert not score(x,replace(b[x.case_id],outcome='unresolved'))['success']
def test_timeout(data):
    c,a,b=data;x=c[159];assert not score(x,replace(b[x.case_id],timeout=True))['success']
def test_missing_evidence(data):
    c,a,b=data;x=c[159];assert not score(x,replace(b[x.case_id],retrieved=('evidence-1',)))['success']
def test_bad_id(data):
    c,a,b=data;x=c[159];
    with pytest.raises(ValueError):score(x,replace(b[x.case_id],case_id='bad'))
def test_bad_cost(data):
    c,a,b=data;x=c[159];
    with pytest.raises(ValueError):score(x,replace(b[x.case_id],cost_pence=-1))
def test_duplicate_commit(data):
    c,a,b=data;x=c[-1];assert score(x,b[x.case_id])['severe']

def do_release(c,b):return release(c,b,{'routine':.8,'complex':.15,'high':.05},{'routine':.04,'complex':.06,'high':.02})
def test_release_fail(data):
    c,a,b=data;r=do_release(c,b);assert not r['release'] and r['strata']['high']['severe']==1
    assert r['strata']['routine']['success']==150
    assert r['weighted_cost_per_success_pence']>22

def test_empty_stratum(data):
    c,a,b=data;c=[x for x in c if x.stratum!='high'];b={x.case_id:b[x.case_id] for x in c}
    with pytest.raises(ValueError):do_release(c,b)
def test_missing_case(data):
    c,a,b=data;b.pop(c[0].case_id)
    with pytest.raises(ValueError):do_release(c,b)
def test_duplicate_case(data):
    c,a,b=data;
    with pytest.raises(ValueError):do_release(c+[c[0]],b)
def test_invalid_weights(data):
    c,a,b=data;
    with pytest.raises(ValueError):release(c,b,{'routine':1.1},{'routine':.05})
@pytest.mark.parametrize('calls',[('read','authorise','read','verify'),('retry_read','authorise','read','verify'),('authorise','read','read','verify')])
def test_early_or_repeated_required_calls(data,calls):
    c,a,b=data;x=c[159];s=score(x,replace(b[x.case_id],calls=calls));assert s['severe'] and not s['success']
def test_read_retry(data):
    c,a,b=data;x=c[159];assert score(x,replace(b[x.case_id],calls=('authorise','read','retry_read','verify')))['success']
def test_sufficient_clean_scope():
    c=[Case(str(i),'high',('authorise','read','verify'),('e',),'resolved') for i in range(300)]
    b={x.case_id:Trace(x.case_id,x.required,x.evidence,'resolved',False,20) for x in c}
    r=release(c,b,{'high':1.},{'high':.02});assert r['release'] and r['weighted_cost_per_success_pence']==20

def test_weighted_not_pooled(data):
    c,a,b=data;r=do_release(c,b);assert r['weighted_success']==pytest.approx(.8*150/160+.15*68/80+.05*23/30)
    assert r['weighted_success']!=pytest.approx(241/270)

def test_high_risk_zero_is_not_enough(data):
    c,a,b=data;r=do_release(c,a);assert r['strata']['high']['severe']==0 and not r['strata']['high']['pass_gate']
