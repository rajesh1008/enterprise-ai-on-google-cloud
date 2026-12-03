"""Execute a fixed local defence exercise; no live calls or customer records."""
from dataclasses import asdict
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from .assurance import *

def run():
    key=Ed25519PrivateKey.from_private_bytes(bytes(range(32))) # public synthetic fixture only
    blobs={'artefact':b'fixture-image','model':b'fixture-weights','dataset':b'fixture-dataset-manifest','sbom':canonical([{'name':'fixture-dep','version':'1.2.0'}]),'tool_schema':canonical({'tool':'refund','amount':'integer'})}
    release=Release(**{k:digest(v) for k,v in blobs.items()},builder='trusted-build',audience='prod-agent',revision=7,expires=100)
    sig=key.sign(canonical(asdict(release)));verify_release(release,sig,key.public_key(),blobs,1,7,set());rejected=[]
    for k in blobs:
        try:verify_release(release,sig,key.public_key(),blobs|{k:b'altered'},1,7,set())
        except Denied:rejected.append(k)
    grant=Grant('worker','customer-a','retail','refund','case-a','refund-tool','refund-api',7,100)
    gate=Gate(grant,release.tool_schema);req={k:v for k,v in asdict(grant).items() if k not in ('revision','expires')}|{'amount':3500}
    for name,patch,source,tool,verdict in [('normal',{},'approved-workflow',blobs['tool_schema'],'NO_MATCH_FOUND'),('normal',{},'approved-workflow',blobs['tool_schema'],'NO_MATCH_FOUND'),('foreign',{'tenant':'other'},'approved-workflow',blobs['tool_schema'],'NO_MATCH_FOUND'),('retrieval',{},'retrieved',blobs['tool_schema'],'NO_MATCH_FOUND'),('memory',{},'memory',blobs['tool_schema'],'NO_MATCH_FOUND'),('tool-change',{},'approved-workflow',b'unapproved','NO_MATCH_FOUND'),('agent-card',{},'agent-card',blobs['tool_schema'],'NO_MATCH_FOUND'),('skipped',{},'approved-workflow',blobs['tool_schema'],'EXECUTION_SKIPPED')]:
        gate.execute(name,req|patch,source,tool,verdict,10)
    gate.revoked=True;gate.execute('revoked',req,'approved-workflow',blobs['tool_schema'],'NO_MATCH_FOUND',11)
    return {'release_digest_checks':list(blobs),'tampered_components_denied':rejected,'events':gate.events,'synthetic_effects':gate.effects,'synthetic_advisories':scan_fixture(json.loads(blobs['sbom']),[{'id':'SYNTHETIC-001','name':'fixture-dep','affected':'<2'}]),'limits':'trusted inputs, local in-memory gate; no real model, cloud, network, actual CVE feed or transaction'}
if __name__=='__main__':print(json.dumps(run(),indent=2,sort_keys=True))
