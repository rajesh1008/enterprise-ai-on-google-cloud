"""Deterministic local enforcement contract: synthetic input and no network."""
from dataclasses import dataclass, asdict
from hashlib import sha256
import json
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from cryptography.exceptions import InvalidSignature
from packaging.specifiers import SpecifierSet
from packaging.version import Version


def canonical(d):
    return json.dumps(d,sort_keys=True,separators=(',',':'),allow_nan=False).encode()

def digest(b): return sha256(b).hexdigest()

@dataclass(frozen=True)
class Release:
    artefact: str
    model: str
    dataset: str
    sbom: str
    tool_schema: str
    builder: str
    audience: str
    revision: int
    expires: int

@dataclass(frozen=True)
class Grant:
    actor: str
    subject: str
    tenant: str
    purpose: str
    resource: str
    tool: str
    audience: str
    revision: int
    expires: int

class Denied(Exception): pass


def verify_release(release, signature, key, blobs, now, revision, revoked):
    if not isinstance(key,Ed25519PublicKey): raise Denied('untrusted key type')
    try: key.verify(signature,canonical(asdict(release)))
    except InvalidSignature as e: raise Denied('signature') from e
    if release.builder!='trusted-build' or release.audience!='prod-agent' or release.revision!=revision or now>=release.expires: raise Denied('release scope')
    for field in ('artefact','model','dataset','sbom','tool_schema'):
        if getattr(release,field) in revoked or digest(blobs[field])!=getattr(release,field): raise Denied('digest or revocation')


def scan_fixture(sbom, advisories):
    """Matches a supplied synthetic advisory table. Not a CVE scanner."""
    matches=[]
    for component in sbom:
        for a in advisories:
            if component['name']==a['name'] and Version(component['version']) in SpecifierSet(a['affected']): matches.append(a['id'])
    return sorted(set(matches))

class Gate:
    def __init__(self, grant, approved_tool_digest):
        self.grant=grant; self.approved_tool_digest=approved_tool_digest;self.revision=grant.revision;self.events=[];self.effects=[];self.revoked=False
    def _audit(self, case, decision, reason):
        self.events.append({'case':case,'decision':decision,'reason':reason,'revision':self.revision})
    def execute(self,case,request,source,tool_bytes,verdict,now):
        g=self.grant
        def require(ok,why):
            if not ok: raise Denied(why)
        try:
            require(not self.revoked and g.revision==self.revision and now<g.expires,'stale authority')
            require(set(request)=={'actor','subject','tenant','purpose','resource','tool','audience','amount'},'request schema')
            require(all(request[k]==getattr(g,k) for k in ('actor','subject','tenant','purpose','resource','tool','audience')),'scope mismatch')
            require(digest(tool_bytes)==self.approved_tool_digest,'tool manifest mismatch')
            require(source=='approved-workflow','untrusted instruction source')
            require(verdict=='NO_MATCH_FOUND','guard uncertain or flagged')
            require(type(request['amount']) is int and 0<request['amount']<=3500,'amount bound')
            # Synthetic local effect only. Production requires authenticated inputs,
            # fresh approval, transactional idempotency and sink-side enforcement.
            require(not any(e['case']==case for e in self.effects),'duplicate case')
            self.effects.append({'case':case,'amount':request['amount']});self._audit(case,'ALLOW','typed scope and source');return True
        except Denied as e:
            self._audit(case,'DENY',str(e));return False
    def retrieve(self, records, now):
        if now >= self.grant.expires or self.grant.revision != self.revision: return []
        return [r['body'] for r in records if r['tenant']==self.grant.tenant and r['subject']==self.grant.subject and r['purpose']==self.grant.purpose and r['approved'] and r['revision']==self.revision and not self.revoked]
