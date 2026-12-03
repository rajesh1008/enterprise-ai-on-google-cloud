import copy,json
import pytest
from gcplab_ext.governance_c236.gate import evaluate,approve,fixture,POLICY

@pytest.mark.parametrize('j,r,u',[('EU','provider','credit'),('EU','controller','credit'),('UK','controller','credit'),('UK','regulated_bank_ima','credit'),('US','creditor','credit'),('US','covered_entity','health'),('IN','regulated_lender','credit'),('IN','data_fiduciary','credit')])
def test_supported(j,r,u):
    assert evaluate(approve(fixture(j,r,u)))['decision']=='LOCAL_POLICY_PASS'
@pytest.mark.parametrize('path',['inference','retrieval','memory','logs','evaluation','backup','support','keys'])
def test_foreign_path(path):
    c=fixture('IN','regulated_lender');c['paths'][path]=['US'];assert 'location:'+path in evaluate(approve(c))['reasons']
def test_future_eu():
    r=evaluate(approve(fixture('EU','provider')));assert r['future_rules']==['EU_CREDIT_HIGH_RISK'] and 'readiness_plan' in r['required_evidence']
def test_future_india():
    r=evaluate(approve(fixture('IN','data_fiduciary')));assert r['future_rules']==['IN_DPDP_CORE'] and 'dpdp_transition_plan' in r['required_evidence']
def test_old_policy_denied_even_if_rule_activates():
    c=fixture('EU','provider');c['date']='2027-12-02';r=evaluate(approve(c));assert 'policy_not_current' in r['reasons'] and 'EU_CREDIT_HIGH_RISK' in r['active_rules']
def test_role_unknown():
    c=fixture('US','provider');assert 'scope_unmapped' in evaluate(approve(c))['reasons']
def test_unknown_jurisdiction():
    c=fixture('ZZ','provider');assert 'unknown_scope' in evaluate(approve(c))['reasons']
def test_unreviewed_scope():
    c=fixture('UK','controller');c['scope_reviewed']=False;assert 'scope_unreviewed' in evaluate(approve(c))['reasons']
def test_missing_evidence():
    c=approve(fixture('US','creditor'));del c['evidence']['adverse_action_reasons'];assert 'evidence:adverse_action_reasons' in evaluate(c)['reasons']
def test_changed_assessment():
    c=approve(fixture('UK','controller'));c['key_mode']='local';assert evaluate(c)['decision']=='HOLD'
def test_expired_evidence():
    c=approve(fixture('UK','controller'));c['evidence']['notice']['expires']=c['date'];assert 'evidence:notice' in evaluate(c)['reasons']
def test_unknown_path():
    c=fixture('EU','controller');del c['paths']['evaluation'];assert 'path_inventory_incomplete' in evaluate(approve(c))['reasons']
def test_disconnected_positive():
    c=fixture('UK','controller');c.update(disconnected_required=True,deployment='disconnected');assert evaluate(approve(c))['decision']=='LOCAL_POLICY_PASS'
def test_disconnected_dependency():
    c=fixture('UK','controller');c.update(disconnected_required=True,deployment='disconnected',external_dependencies=['remote_identity']);assert 'disconnection_unproven' in evaluate(approve(c))['reasons']
def test_external_key():
    c=fixture('EU','controller');c.update(external_key_required=True,key_mode='provider');assert 'key_control' in evaluate(approve(c))['reasons']
def test_automated_human_review():
    c=fixture('US','creditor');c.update(automated=True,meaningful_human_review=False);assert 'internal_human_review_required' in evaluate(approve(c))['reasons']
def test_multirole_union():
    c=fixture('UK','controller');c['scopes'].append({'jurisdiction':'EU','role':'controller'});r=evaluate(approve(c));assert {'EU_ADM','UK_ADM'}<=set(r['active_rules'])
def test_policy_digest():
    c=approve(fixture('US','creditor'));r=evaluate(c,POLICY.read_bytes()+b' ');assert 'policy_digest_mismatch' in r['reasons'] and r['decision']=='HOLD'
