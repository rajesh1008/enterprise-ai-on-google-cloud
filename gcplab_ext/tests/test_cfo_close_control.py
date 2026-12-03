import pytest
from copy import deepcopy
from dataclasses import replace
from decimal import Decimal
from gcplab_ext.analytics.cfo import CFO,NORTH,Refusal,execute
from gcplab_ext.analytics.close_control import *

def request(metric='profit',period='2026-09',edition='published',**kw):return dict(metric=metric,period=period,edition=edition,**kw)

@pytest.mark.parametrize('edition,expected',[('published','4200.00'),('restated','4284.00')])
def test_close(edition,expected):
    s=ReleaseService();r=s.issue(CFO.subject,request(edition=edition),1); assert s.deliver(CFO.subject,r['token'],s.draft_for_trusted_renderer(r['token']),2)['claims'][0]['value']==expected

@pytest.mark.parametrize('period,edition',[('2026-08','published'),('2026-11','published'),('2026-10','restated')])
def test_unavailable_close(period,edition):
    with pytest.raises(Refusal):closed_fixture(period,edition)

@pytest.mark.parametrize('currency,rate',[('EUR','0.85'),('USD','1'),('GBP','0.99')])
def test_fx_denied(currency,rate):
    with pytest.raises(Refusal):converted_minor(100,currency,rate)

def test_fx_exact():assert converted_minor(10000,'EUR','0.84')==8400

@pytest.mark.parametrize('metric,denom',[('cac','new_customers'),('cost_to_serve','service_events')])
def test_weighted(metric,denom):
    f=closed_fixture('2026-09','published'); rows=[r for r in f['facts'] if r['tenant']=='bank' and r['month']=='2026-09']; cost={'cac':'acquisition_cost','cost_to_serve':'service_cost'}[metric]; expected=Decimal(sum(r[cost] for r in rows))/100/Decimal(sum(r[denom] for r in rows)); naive=sum(Decimal(r[cost])/100/Decimal(r[denom]) for r in rows)/len(rows); assert expected!=naive
    out=execute(f,{'metric':metric,'start':'2026-09','end':'2026-09'})['rows'][0];assert Decimal(out['value'])==expected.quantize(Decimal('.01'))

@pytest.mark.parametrize('field',['metric','period','edition'])
def test_clarify(field):
    c=request();del c[field];assert clarify(c,CFO)=={'status':'CLARIFY','fields':[field]}

@pytest.mark.parametrize('c',[request('margin'),request('revenue',period='last month'),request(edition='latest'),request(group=['customer_ref']),request(branch='W1'),request(tenant='partner')])
def test_plan_refusal(c):
    with pytest.raises(Refusal):clarify(c,CFO)

@pytest.mark.parametrize('field,value',[('value','999'),('unit','USD'),('period','2026-10'),('edition','restated'),('snapshot_sha256','fake'),('query_sha256','fake'),('metric','revenue'),('group',{'branch':'S1'})])
def test_claim_tamper(field,value):
    s=ReleaseService();r=s.issue(CFO.subject,request(),1);draft=s.draft_for_trusted_renderer(r['token']);draft[0][field]=value
    with pytest.raises(Refusal):s.deliver(CFO.subject,r['token'],draft,2)

@pytest.mark.parametrize('mode',['revoke','revision','purpose','expired','before','different-subject','unknown-token'])
def test_delivery(mode):
    s=ReleaseService();r=s.issue(CFO.subject,request(),10);who=CFO.subject;now=11;token=r['token']
    if mode=='revoke':del s.policy[who]
    if mode=='revision':s.policy[who]=replace(CFO,revision=2)
    if mode=='purpose':s.policy[who]=replace(CFO,purpose='other')
    if mode=='expired':now=70
    if mode=='before':now=9
    if mode=='different-subject':who=NORTH.subject
    if mode=='unknown-token':token='x'
    with pytest.raises(Refusal):s.deliver(who,token,s.draft_for_trusted_renderer(r['token']),now)

@pytest.mark.parametrize('c',[request('revenue'),request('revenue',branch='N1',group=['product']),request('revenue',branch='N1',edition='restated'),request('opex',branch='N1'),request('revenue',branch='S1')])
def test_restricted_differencing(c):
    with pytest.raises(Refusal):ReleaseService().issue(NORTH.subject,c,1)

def test_replay_and_revocation():
    s=ReleaseService();r=s.issue(NORTH.subject,request('revenue',branch='N1'),1);first=s.deliver(NORTH.subject,r['token'],s.draft_for_trusted_renderer(r['token']),2);again=s.deliver(NORTH.subject,r['token'],s.draft_for_trusted_renderer(r['token']),3);assert not first['replay'] and again['replay'] and len(s.audit)==1
    assert set(first['claims'][0])=={'group','value','unit','metric','period','edition',}
    del s.policy[NORTH.subject]
    with pytest.raises(Refusal):s.deliver(NORTH.subject,r['token'],s.draft_for_trusted_renderer(r['token']),4)

def test_repeated_new_request():
    s=ReleaseService();c=request('revenue',branch='N1');a=s.issue(NORTH.subject,c,1);b=s.issue(NORTH.subject,c,2);assert a['token']!=b['token'] and s.draft_for_trusted_renderer(a['token'])==s.draft_for_trusted_renderer(b['token']);s.deliver(NORTH.subject,a['token'],s.draft_for_trusted_renderer(a['token']),3);s.deliver(NORTH.subject,b['token'],s.draft_for_trusted_renderer(b['token']),4);assert len(s.cohort_history)==1

def test_determinism():assert demo()==demo()


def test_pending_never_contains_values():
    s=ReleaseService();r=s.issue(CFO.subject,request(),1);assert set(r)=={"status","token"}
