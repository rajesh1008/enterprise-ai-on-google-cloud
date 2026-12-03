import json
from dataclasses import replace, asdict
import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from gcplab_ext.security.assurance import *

# Fixed synthetic test key, never a production key.
KEY=Ed25519PrivateKey.from_private_bytes(bytes(range(32)))
BLOBS={k:k.encode() for k in ('artefact','model','dataset','sbom','tool_schema')}
REL=Release(**{k:digest(v) for k,v in BLOBS.items()},builder='trusted-build',audience='prod-agent',revision=7,expires=100)
GRANT=Grant('worker','customer-a','retail','refund','case-a','refund-tool','refund-api',7,100)
REQ={k:v for k,v in asdict(GRANT).items() if k not in ('revision','expires')}|{'amount':3500}

def signature(r=REL):return KEY.sign(canonical(asdict(r)))
def test_release_accepts():verify_release(REL,signature(),KEY.public_key(),BLOBS,10,7,set())
@pytest.mark.parametrize('field',list(BLOBS))
def test_tampered_component(field):
    with pytest.raises(Denied):verify_release(REL,signature(),KEY.public_key(),BLOBS|{field:b'other'},10,7,set())
@pytest.mark.parametrize('change',[{'builder':'other'},{'audience':'dev'},{'expires':10},{'revision':6}])
def test_signed_but_outside_policy(change):
    r=replace(REL,**change)
    with pytest.raises(Denied):verify_release(r,signature(r),KEY.public_key(),BLOBS,10,7,set())
def test_revoked_release():
    with pytest.raises(Denied):verify_release(REL,signature(),KEY.public_key(),BLOBS,10,7,{REL.dataset})
def test_wrong_signer():
    with pytest.raises(Denied):verify_release(REL,signature(),Ed25519PrivateKey.generate().public_key(),BLOBS,10,7,set())
@pytest.mark.parametrize('field',['actor','subject','tenant','purpose','resource','tool','audience'])
def test_confused_deputy(field):
    g=Gate(GRANT,REL.tool_schema);assert not g.execute('c',REQ|{field:'other'},'approved-workflow',BLOBS['tool_schema'],'NO_MATCH_FOUND',10);assert not g.effects
@pytest.mark.parametrize('verdict',['MATCH_FOUND','EXECUTION_SKIPPED','ERROR','UNKNOWN'])
def test_guard_fail_closed(verdict):
    g=Gate(GRANT,REL.tool_schema);assert not g.execute('c',REQ,'approved-workflow',BLOBS['tool_schema'],verdict,10)
@pytest.mark.parametrize('source',['retrieved','memory','tool-response','agent-card'])
def test_untrusted_source(source):
    g=Gate(GRANT,REL.tool_schema);assert not g.execute('c',REQ,source,BLOBS['tool_schema'],'NO_MATCH_FOUND',10)
def test_tool_manifest():
    g=Gate(GRANT,REL.tool_schema);assert not g.execute('c',REQ,'approved-workflow',b'changed','NO_MATCH_FOUND',10)
def test_revocation_replay_and_audit():
    g=Gate(GRANT,REL.tool_schema); assert g.execute('c',REQ,'approved-workflow',BLOBS['tool_schema'],'NO_MATCH_FOUND',10); assert not g.execute('c',REQ,'approved-workflow',BLOBS['tool_schema'],'NO_MATCH_FOUND',11);g.revoked=True;assert not g.execute('d',REQ,'approved-workflow',BLOBS['tool_schema'],'NO_MATCH_FOUND',12);assert len(g.effects)==1;assert [e['decision'] for e in g.events]==['ALLOW','DENY','DENY']
def test_memory_isolation():
    g=Gate(GRANT,REL.tool_schema);r={'tenant':'retail','subject':'customer-a','purpose':'refund','approved':True,'revision':7,'body':'approved'}; assert g.retrieve([r,r|{'tenant':'other','body':'foreign'},r|{'approved':False,'body':'unreviewed'},r|{'revision':6,'body':'stale'},r|{'subject':'other','body':'wrong subject'}],10)==['approved'];assert g.retrieve([r],100)==[];g.revoked=True;assert g.retrieve([r],10)==[]
def test_synthetic_advisory():
    assert scan_fixture([{'name':'fixture-dep','version':'1.2.0'},{'name':'fixture-dep','version':'2.0.0'}],[{'name':'fixture-dep','affected':'<2','id':'SYNTHETIC-001'}])==['SYNTHETIC-001']
@pytest.mark.parametrize('amount',[True,-1,3501,3.5])
def test_amount(amount):
    g=Gate(GRANT,REL.tool_schema);assert not g.execute('c',REQ|{'amount':amount},'approved-workflow',BLOBS['tool_schema'],'NO_MATCH_FOUND',10)
