"""Bounded synthetic governance gate. Input facts are supplied by trusted reviewers,
not inferred from legal text or verified against real infrastructure."""
from datetime import date
from hashlib import sha256
import json
from pathlib import Path

POLICY=Path(__file__).with_name('policy.json')
EXPECTED_POLICY_SHA256='64cd7faca1a030b13015a7a98f414f5f47659bee9e908d5e24c732424bf7a8fb'
JURISDICTIONS={'EU','UK','US','IN'}
ROLES={'provider','deployer','controller','regulated_bank_ima','creditor','covered_entity','regulated_lender','data_fiduciary'}
USES={'credit','health','internal_search'}

def digest(value):
    return sha256(json.dumps(value,sort_keys=True,separators=(',',':')).encode()).hexdigest()

def evaluate(case, policy_bytes=None):
    raw=POLICY.read_bytes() if policy_bytes is None else policy_bytes
    p=json.loads(raw); when=date.fromisoformat(case['date'])
    deny=[]; required=set(); applied=[]; future=[]
    if sha256(raw).hexdigest()!=EXPECTED_POLICY_SHA256: deny.append('policy_digest_mismatch')
    if not date.fromisoformat(p['reviewed'])<=when<date.fromisoformat(p['expires']): deny.append('policy_not_current')
    scopes=case.get('scopes',[])
    use=case.get('use')
    if use not in USES or not scopes or any(s.get('jurisdiction') not in JURISDICTIONS or s.get('role') not in ROLES for s in scopes): deny.append('unknown_scope')
    if not case.get('scope_reviewed',False): deny.append('scope_unreviewed')
    # Rules are a curated minimum; unmatched scope is not evidence of non-applicability.
    for s in scopes:
        matched=[r for r in p['rules'] if r['jurisdiction']==s.get('jurisdiction') and r['role']==s.get('role') and r['use']==use]
        if not matched: deny.append('scope_unmapped')
    for r in p['rules']:
        if r['use'] not in ('*',use): continue
        if r['jurisdiction']!='*' and not any(r['jurisdiction']==s.get('jurisdiction') and r['role']==s.get('role') for s in scopes): continue
        if when>=date.fromisoformat(r['effective']):
            required.update(r['requires']); applied.append(r['id'])
        else:
            required.update(r.get('prepare',[])); future.append(r['id'])
    # Evidence must be bound to the exact assessment and be current. This is
    # reference validation, not authentication or semantic verification.
    binding=digest({'policy_sha256':sha256(raw).hexdigest(),'case':{k:v for k,v in case.items() if k!='evidence'}})
    for item in required:
        e=case.get('evidence',{}).get(item,{})
        if e.get('binding')!=binding or e.get('status')!='approved' or not e.get('reviewer') or not e.get('expires','')>case['date']:
            deny.append('evidence:'+item)
    allowed=set(case.get('allowed_locations',[])); locations=case.get('paths',{})
    # Contractually required path inventory for this exercise. Unknown path fails closed.
    paths={'inference','retrieval','memory','logs','evaluation','backup','support','keys'}
    if not allowed or set(locations)!=paths: deny.append('path_inventory_incomplete')
    for k,v in locations.items():
        if not isinstance(v,list) or not v or not set(v)<=allowed: deny.append('location:'+k)
    if case.get('disconnected_required') and (case.get('deployment')!='disconnected' or case.get('external_dependencies')!=[]): deny.append('disconnection_unproven')
    if case.get('external_key_required') and case.get('key_mode')!='external': deny.append('key_control')
    if case.get('deployment') not in {'regional','self_hosted','disconnected'}: deny.append('deployment_unknown')
    if case.get('significant_decision') and case.get('automated'):
        if not case.get('meaningful_human_review'): deny.append('internal_human_review_required')
    return {'decision':'HOLD' if deny else 'LOCAL_POLICY_PASS','reasons':sorted(set(deny)), 'active_rules':sorted(applied),'future_rules':sorted(future),'required_evidence':sorted(required),'policy_sha256':sha256(raw).hexdigest(),'case_binding':binding}

def approve(case):
    """Create explicitly synthetic trusted evidence for the local exercise."""
    case={k:v for k,v in case.items() if k!='evidence'}
    r=evaluate(case)
    return dict(case,evidence={k:{'binding':r['case_binding'],'status':'approved','reviewer':'fixture-reviewer','expires':'2027-01-02'} for k in r['required_evidence']})

def fixture(jurisdiction,role,use='credit'):
    return {'date':'2026-12-02','use':use,'scopes':[{'jurisdiction':jurisdiction,'role':role}], 'scope_reviewed':True,'allowed_locations':[jurisdiction], 'paths':{k:[jurisdiction] for k in ('inference','retrieval','memory','logs','evaluation','backup','support','keys')},'deployment':'regional','external_dependencies':[],'key_mode':'external','external_key_required':False,'disconnected_required':False,'significant_decision':use=='credit','automated':False,'meaningful_human_review':True}
