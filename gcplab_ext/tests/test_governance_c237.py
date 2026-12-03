import copy,json,sqlite3
import pytest
from gcplab_ext.governance_c237.assurance import *

@pytest.fixture
def signed():
    p=json.loads(POLICY.read_text());k=fixture_keys();c=case('IN_INSURER','insurance_records','IN');s,t,e=issue(c,p,k)
    return c,p,k,s,t,e

@pytest.mark.parametrize('scope,use,loc',[('IN_INSURER','insurance_records','IN'),('NY_INSURER','insurance_pricing','US'),('NYC_EMPLOYER','employment_screening','US'),('IL_EMPLOYER','employment_screening','US'),('CO_DEPLOYER','employment_screening','US'),('EU_CONTROLLER','customer_service','EU'),('UK_CONTROLLER','customer_service','UK')])
def test_scopes(scope,use,loc):
    p=json.loads(POLICY.read_text());k=fixture_keys();c=case(scope,use,loc);s,t,e=issue(c,p,k);assert evaluate(c,p,s,t,e)['decision']=='LOCAL_POLICY_PASS'

def test_future():
    p=json.loads(POLICY.read_text());k=fixture_keys();c=case('CO_DEPLOYER','employment_screening','US');s,t,e=issue(c,p,k);r=evaluate(c,p,s,t,e);assert r['prepare']==['CO_ADMT'] and 'transition_CO_ADMT' in r['requirements']
    c['date']='2027-01-01';s,t,e=issue(c,p,k);assert evaluate(c,p,s,t,e)['active']==['CO_ADMT'] # fixture approvals expired; do not assert admission

@pytest.mark.parametrize('name',['policy','signature','revoked','scope','evidence','expiry','role','location','approval','review','transfer','stale','malformed','artifact'])
def test_denials(signed,name):
    c,p,k,s,t,e=signed;revoked=set()
    if name=='policy':p['expires']='2028-01-01'
    if name=='signature':s='00'*64
    if name=='revoked':revoked.add('legal_reviewer')
    if name=='scope':c['scopes']=['UNKNOWN']
    if name=='evidence':del e['applicability']
    if name=='expiry':
        b=e['applicability']['body'];b['expires']=c['date'];e['applicability']['sig']=sign(k['legal_reviewer'],'evidence',b)
    if name=='role':
        b=e['applicability']['body'];e['applicability']['sig']=sign(k['risk_reviewer'],'evidence',b)
    if name=='location':c['paths']['backup']=['US'];s,t,e=issue(c,p,k)
    if name=='approval':c['meaningful_review']=False
    if name=='review':c['scope_reviewed']=False;s,t,e=issue(c,p,k)
    if name=='transfer':c['external_transfer']=True;s,t,e=issue(c,p,k)
    if name=='stale':c['date']='2027-01-02'
    if name=='malformed':c['paths']=None
    if name=='artifact':e['applicability']['artifact']['statement']='altered'
    assert evaluate(c,p,s,t,e,revoked=revoked)['decision']=='HOLD'

def test_fairness():
    r=fairness(fairness_fixture());assert r['groups']['A']['selection_rate']==.6 and r['groups']['B']['selection_rate']==.4;assert r['groups']['A']['tpr']==.8 and r['groups']['B']['tpr']==.4;assert r['decision']=='HOLD';assert r['groups']['D']['missing_labels']==1;assert not r['groups']['C']['sufficient_for_internal_review']
@pytest.mark.parametrize('bad',[('x','A',1,float('nan')),('x','A',2,.1),('x','A',0,1.1)])
def test_bad_fairness(bad):
    with pytest.raises(ValueError):fairness([bad])
def test_duplicate_fairness():
    with pytest.raises(ValueError):fairness([('x','A',1,.5)]*2)

def test_restore_and_rights(tmp_path):
    source=sqlite3.connect(tmp_path/'source.db');init(source);sample_records(source);key=fixture_keys()['exit_owner'];b=export_bundle(source,key)
    r=rights_delete(source,'t1','s1','2026-12-02');assert r=={'retained':['r1','r3'],'deleted':['r2']}
    destination=sqlite3.connect(tmp_path/'dest.db');init(destination);tombs=dict(source.execute('SELECT * FROM tombstones'))
    result=restore(b,key.public_key(),destination,tombs);assert result=={'restored':3,'suppressed':['r2'],'integrity':'ok'}
    assert destination.execute('SELECT id FROM records ORDER BY id').fetchall()==source.execute('SELECT id FROM records ORDER BY id').fetchall()
    assert export_bundle(destination,key)['body']==export_bundle(source,key)['body']

@pytest.mark.parametrize('mutation',['body','sig','manifest','schema','count'])
def test_bad_bundle(tmp_path,mutation):
    a=sqlite3.connect(tmp_path/'a.db');init(a);sample_records(a);k=fixture_keys()['exit_owner'];b=export_bundle(a,k);d=sqlite3.connect(tmp_path/'d.db');init(d)
    if mutation=='body':b['body']['records'][0][4]='changed'
    if mutation=='sig':b['sig']='00'*64
    if mutation=='manifest':b['manifest']['sha256']='0'*64
    if mutation=='schema':b['body']['schema']='unknown';b['manifest']['schema']='unknown';b['manifest']['sha256']=digest(b['body']);b['sig']=sign(k,'exit',b['manifest'])
    if mutation=='count':b['manifest']['record_count']=99;b['sig']=sign(k,'exit',b['manifest'])
    with pytest.raises(ValueError):restore(b,k.public_key(),d,{})
    assert d.execute('SELECT COUNT(*) FROM records').fetchone()[0]==0

def test_accessibility():
    from gcplab_ext.governance_c237.accessibility import run
    r=run();assert r['focus_order']==['case','reason','submit'];assert r['label_matches']==1;assert r['status']=='Synthetic review request recorded.';assert r['negative_label_matches']==0;assert r['negative_first_focus']=='unlabelled'
