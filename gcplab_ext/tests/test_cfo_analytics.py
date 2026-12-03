import copy, dataclasses, pytest
from gcplab_ext.analytics.cfo import *

@pytest.fixture
def f(): return make_fixture()
def req(metric='revenue',**kw): return dict(metric=metric,start='2026-09',end='2026-10',**kw)

@pytest.mark.parametrize('metric,value', [('revenue','18240.00'),('profit','10640.00'),('opex','6840.00'),('credit_loss','760.00'),('cac','12.00'),('cost_to_serve','3.00'),('cost_income_ratio','37.50')])
def test_control_values(f,metric,value): assert execute(f,req(metric))['rows'][0]['value']==value

def test_stock(f): assert execute(f,dict(metric='portfolio_balance',start='2026-09',end='2026-09'))['rows'][0]['value']=='60000.00'
def test_stock_range_rejected(f):
    with pytest.raises(Refusal): execute(f,req('portfolio_balance'))
def test_row_and_tenant_scope(f):
    a=execute(f,req(group=['branch']),NORTH);assert a['scoped_fact_count']==8 and a['rows'][0]['value']=='4320.00' and len(a['rows'])==1
    assert a['rows'][0]['group']=={'branch':'N1'}
def test_scd_historical_regions(f):
    result=execute(f,req(group=['region']))['rows']; assert [(x['group']['region'],x['value']) for x in result]==[('Central','3120.00'),('North','1200.00'),('South','13920.00')]
def test_group_reconciliation(f):
    r=execute(f,req('profit',group=['product','channel']))['rows'];assert len(r)==4 and sum(x['numerator'] for x in r)==1064000
@pytest.mark.parametrize('patch',[{'metric':'sales'},{'metric':'profit; DROP TABLE scoped_facts'},{'sql':'SELECT * FROM scoped_facts'},{'tenant':'partner'},{'group':['customer_ref']},{'group':['branch','branch']},{'group':['branch','product','channel']},{'group':['branch); SELECT 1 --']},{'branch':'W1'},{'branch':"N1' OR '1'='1"},{'start':'2026-11'},{'end':'2026-08'},{'group':'branch'},{'metric':['revenue']},{'group':[{}]}])
def test_reject_bad_proposals(f,patch):
    request=req();request.update(patch)
    with pytest.raises(Refusal): execute(f,request)
def test_column_metric_denied(f):
    with pytest.raises(Refusal): execute(f,req('profit'),NORTH)
def test_branch_denied(f):
    with pytest.raises(Refusal): execute(f,req(branch='S1'),NORTH)
def test_purpose_denied(f):
    with pytest.raises(Refusal): execute(f,req(),dataclasses.replace(CFO,purpose='marketing'))
def test_budget(f):
    with pytest.raises(Refusal): execute(f,req(),dataclasses.replace(CFO,max_work=1))
def test_result_cap(f):
    with pytest.raises(Refusal): execute(f,req(group=['branch']),dataclasses.replace(CFO,max_rows=1))
def test_duplicate_fact(f):
    f['facts'].append(copy.deepcopy(f['facts'][0]));
    with pytest.raises(Refusal,match='duplicate'):execute(f,req())
def test_duplicate_grain_different_id(f):
    r=copy.deepcopy(f['facts'][0]);r['id']='new-id';f['facts'].append(r)
    with pytest.raises(Refusal,match='duplicate'):execute(f,req())
def test_duplicate_dimension(f):
    f['dimensions'].append(copy.deepcopy(f['dimensions'][0]))
    with pytest.raises(Refusal):execute(f,req())
def test_overlapping_dimension(f):
    d=copy.deepcopy(f['dimensions'][0]);d['key']='duplicate-version';f['dimensions'].append(d)
    with pytest.raises(Refusal,match='overlapping'):execute(f,req())
def test_cross_tenant_join(f):
    f['facts'][0]['dim_key']=next(d['key'] for d in f['dimensions'] if d['tenant']=='partner')
    with pytest.raises(Refusal,match='wrong-time'):execute(f,req())
def test_wrong_time_join(f):
    f['facts'][0]['dim_key']=f['dimensions'][1]['key']
    with pytest.raises(Refusal):execute(f,req())
def test_null_measure(f):
    f['facts'][0]['interest']=None
    with pytest.raises(Refusal):execute(f,req())
def test_zero_denominator(f):
    for r in f['facts']:r['service_events']=0
    assert execute(f,req('cost_to_serve'))['rows'][0]['value'] is None

def test_reference_independent(f,monkeypatch):
    import gcplab_ext.analytics.cfo as cfo
    monkeypatch.setattr(cfo,'compile_plan',lambda p:'SELECT SUM(interest) AS numerator, COUNT(*) AS fact_count FROM scoped_facts')
    with pytest.raises(Refusal,match='reconciliation'):execute(f,req())
@pytest.mark.parametrize('sql',['SELECT customer_ref FROM scoped_facts','SELECT name FROM sqlite_master','DELETE FROM scoped_facts','SELECT random() FROM scoped_facts','SELECT SUM(interest), COUNT(*) FROM scoped_facts; SELECT 1'])
def test_sql_engine_defence(f,monkeypatch,sql):
    import gcplab_ext.analytics.cfo as cfo
    monkeypatch.setattr(cfo,'compile_plan',lambda p:sql)
    with pytest.raises(sqlite3.Error):execute(f,req())
def test_fanout_control(f):
    import sqlite3
    db=sqlite3.connect(':memory:');db.executescript('CREATE TABLE fact(id INT, pence INT); CREATE TABLE bridge(id INT, tag TEXT); INSERT INTO fact VALUES(1,100),(2,100); INSERT INTO bridge VALUES(1,"a"),(1,"b"),(2,"a");')
    naive=db.execute('SELECT SUM(pence) FROM fact JOIN bridge USING(id)').fetchone()[0]
    distinct=db.execute('SELECT SUM(DISTINCT pence) FROM fact JOIN bridge USING(id)').fetchone()[0]
    correct=db.execute('SELECT SUM(pence) FROM fact WHERE EXISTS (SELECT 1 FROM bridge WHERE bridge.id=fact.id)').fetchone()[0]
    assert (naive,distinct,correct)==(300,100,200)

def test_receipt_deterministic(f):assert execute(f,req())==execute(f,req())
def test_fixture_control_totals(f):assert f['fixture_ledger_profit_pence']=={'bank/2026-09':420000,'bank/2026-10':644000,'partner/2026-09':6020000,'partner/2026-10':6244000}

def test_financial_control_total_mismatch(f):
    f['facts'][0]['fees']+=1
    with pytest.raises(Refusal,match='financial control total'):execute(f,req())

def test_partner_scope(f):
    p=dataclasses.replace(CFO,subject='partner-cfo',tenant='partner',branches=('N1','W1'))
    assert execute(f,req('profit'),p)['rows'][0]['value']=='122640.00'

def test_cloud_statement_local_static(f):
    import importlib.util
    from pathlib import Path
    path=Path(__file__).parents[1]/'cloud/analytics/bigquery_adapter.py'
    spec=importlib.util.spec_from_file_location('static_bq',path); mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
    sql,params=mod.reviewed_statement(req(branch='N1',group=['product']),NORTH,{('north-manager','bank',1,'revenue'):'example-project.finance.north_revenue'})
    assert '`example-project.finance.north_revenue`' in sql and '@branch' in sql and params['branch']=='N1' and 'N1' not in sql
