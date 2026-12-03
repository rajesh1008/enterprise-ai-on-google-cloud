from datetime import date
from fractions import Fraction as F
import pytest
from gcplab_ext.finops_c239.assurance import *
from gcplab_ext.finops_c239.run import line,fixture

def test_fixture():
    x=fixture();assert x['tariff_quotes']==[('v1',2000),('v2',3000)];assert x['invoice_totals']=={'202611/input':'1600','202612/input':'1800','202612/network':'150','202612/tax':'30'};assert x['net_residual']=='0' and x['absolute_residual']=='60';assert x['historical']['platform_allocation']==328 and x['historical']['canary']=='HOLD_QUALITY';assert not x['quality']['pass_gate'];assert x['cohort']['approved_value']==100
@pytest.mark.parametrize('qty',[-1,True,1.5])
def test_qty(qty):
    with pytest.raises(ValueError):quote([],date(2026,12,1),'input','token',qty)
def test_tariff_overlap():
    t=Tariff('a',date(2026,1,1),date(2027,1,1),'x','u',1)
    with pytest.raises(ValueError):quote([t,t],date(2026,12,1),'x','u',1)
def test_expired():
    with pytest.raises(ValueError):quote([Tariff('a',date(2026,1,1),date(2026,12,1),'x','u',1)],date(2026,12,1),'x','u',1)
def test_wrong_unit():
    with pytest.raises(ValueError):quote([Tariff('a',date(2026,1,1),date(2027,1,1),'x','u',1)],date(2026,12,1),'x','other',1)
def test_replay(tmp_path):
    c=Close(tmp_path/'a');r=line('a','202611','202611','x','charge',100);assert c.add(r);assert not c.add(r)
    with pytest.raises(ValueError):c.add(dict(r,amount_usd_micro=101))
@pytest.mark.parametrize('changes',[{'fx_den':0},{'usage_month':'202613'},{'amount_usd_micro':-1},{'kind':'unknown'},{'corrects':'x'}])
def test_invalid_line(tmp_path,changes):
    c=Close(tmp_path/'a');r=line('a','202611','202611','x','charge',100)
    with pytest.raises(ValueError):c.add(dict(r,**changes))
def test_correction(tmp_path):
    c=Close(tmp_path/'a');c.add(line('a','202611','202611','x','charge',100));r=line('b','202611','202612','x','reversal',-100,corrects='a');assert c.add(r)
    with pytest.raises(ValueError):c.add(dict(r,id='c'))
    assert c.add(line('d','202611','202612','x','replacement',80,corrects='a'))
    assert c.totals('usage_month')[('202611','x')]==64
@pytest.mark.parametrize('kind,amount,sku',[('reversal',-99,'x'),('reversal',-100,'y'),('replacement',80,'x')])
def test_bad_correction(tmp_path,kind,amount,sku):
    c=Close(tmp_path/'a');c.add(line('a','202611','202611','x','charge',100))
    with pytest.raises(ValueError):c.add(line('b','202611','202612',sku,kind,amount,corrects='a'))
def test_cache_expiry():
    assert cache_trace([(0,'x'),(1,'x'),(2,'x')],2,5,1,6,1)==dict(hits=1,misses=2,cost=15,baseline=18)
def test_cache_scope():
    assert cache_trace([(0,'A/v1'),(1,'B/v1'),(2,'A/v2')],10,1,0,1,1)['hits']==0
def test_cache_order():
    with pytest.raises(ValueError):cache_trace([(2,'a'),(1,'a')],1,1,1,1,1)
def test_schedule():
    j=[('a',0,3,4),('b',0,3,4)];assert schedule(j,1)['jobs'][1]['status']=='deadline_refused';assert schedule(j,2)['utilisation']=='1'
def test_duplicate_jobs():
    with pytest.raises(ValueError):schedule([('a',0,1,2),('a',1,1,2)],1)
def test_missing_risk():assert not quality_gate([('a','success',False,1)],{'a':F(1),'b':F(1)})['pass_gate']
def test_severe():assert not quality_gate([('a','success',True,1)],{'a':F(1)})['pass_gate']
def test_pending():assert not quality_gate([('a','pending',False,1)],{'a':F(1)})['pass_gate']
def test_eligible():assert quality_gate([('a','success',False,1)],{'a':F(1)})['pass_gate']
def test_portfolio():assert portfolio([(F(1,2),-100),(F(1,2),200)])==dict(expected_npv='50',loss_probability='1/2',worst=-100)
def test_invalid_prob():
    with pytest.raises(ValueError):portfolio([(F(1,3),100)])
def test_cohort_duplicate():
    r=('a',True,'success',True,True,1,True)
    with pytest.raises(ValueError):cohort([r,r])
def test_review_gate():assert cohort([('a',True,'success',True,False,500,True)])['approved_value']==0

def test_batch():
    r=batch_trace([('a',0,7),('b',1,3),('c',2,3),('d',4,10)],4,2,3,8);assert [x['route'] for x in r['rows']]==['batch','fallback','refuse','batch'];assert r['cost']==14

def test_batch_invalid():
    with pytest.raises(ValueError):batch_trace([],0,1,1,1)
