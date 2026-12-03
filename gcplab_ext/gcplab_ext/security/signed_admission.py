"""Local defensive release and action contracts, not a cloud IAM or SLSA implementation."""
from dataclasses import dataclass
from pathlib import Path
import os, stat, json, sqlite3
from cryptography.exceptions import InvalidSignature
from .assurance import canonical, digest, Denied
from gcplab_ext.credit.safe_format import decode, MAX_BYTES

@dataclass(frozen=True)
class TrustedKey:
    public: object
    role: str
    start: int
    end: int

@dataclass(frozen=True)
class Envelope:
    key_id: str
    body: bytes
    signature: bytes

def envelope_digest(envelope):
    return digest(canonical({"key_id":envelope.key_id,"body_sha256":digest(envelope.body),"signature_hex":envelope.signature.hex()}))

def sign(key_id, private, body):
    raw=canonical(body)
    return Envelope(key_id,raw,private.sign(raw))

class Trust:
    def __init__(self, keys, revision):
        self.keys=dict(keys); self.revision=revision
        self.revoked=set(); self.quarantined=set()
    def verify(self, envelope, role, now):
        key=self.keys.get(envelope.key_id)
        if key is None or envelope.key_id in self.revoked or key.role!=role or not key.start<=now<key.end:
            raise Denied('key scope or validity')
        try:
            key.public.verify(envelope.signature,envelope.body)
            body=json.loads(envelope.body)
            if canonical(body)!=envelope.body or type(body) is not dict: raise Denied('noncanonical envelope')
        except (InvalidSignature, ValueError, TypeError) as e: raise Denied('invalid envelope') from e
        if body.get('revision')!=self.revision or type(body.get('expires')) is not int or now>=body['expires']:
            raise Denied('stale evidence')
        return body

class SignedCreditLoader:
    """Independent deployment pin. The registry index is intentionally not a trust root."""
    def __init__(self, root, trust, expected, release, approval, now, evidence_root):
        self.root=Path(root);self.trust=trust;self.expected=dict(expected)
        self.release=release;self.approval=approval;self.now=now;self.evidence_root=Path(evidence_root)
    def get(self, name, ref):
        e=self.expected
        r=self.trust.verify(self.release,'builder',self.now)
        a=self.trust.verify(self.approval,'validator',self.now)
        if self.release.key_id==self.approval.key_id: raise Denied('independent signer required')
        if r!=e or a!={'release_digest':envelope_digest(self.release),'decision':'APPROVE','revision':e['revision'],'expires':e['expires']}:
            raise Denied('release or approval binding')
        if name!=e['model_name'] or ref not in (e['version'],'champion') or e['model_sha256'] in self.trust.quarantined:
            raise Denied('model not authorised')
        for file,field in [('software_inventory.json','inventory_sha256'),('model_lineage.json','lineage_sha256')]:
            try:
                blob=(self.evidence_root/file).read_bytes()
            except OSError as exc: raise Denied('missing provenance') from exc
            if digest(blob)!=e[field]:raise Denied('provenance substitution')
        filename=e['filename']
        if Path(filename).name!=filename or not filename.endswith('.json'):raise Denied('unexpected artefact')
        # Read once through an opened descriptor; do not reopen after verification.
        try:
            fd=os.open(self.root/filename,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
            with os.fdopen(fd,'rb') as f:
                if not stat.S_ISREG(os.fstat(f.fileno()).st_mode): raise Denied('not regular file')
                blob=f.read(MAX_BYTES+1)
        except OSError as exc: raise Denied('artefact unavailable') from exc
        if digest(blob)!=e['model_sha256']: raise Denied('artefact substitution')
        return decode(blob),{'version':e['version'],'sha256':e['model_sha256']}

class ActionGate:
    """Signed simulated authority and guard, atomic local replay check and audit."""
    def __init__(self, db, trust, expected):
        self.db=str(db);self.trust=trust;self.expected=dict(expected)
        with sqlite3.connect(self.db) as c:
            c.executescript('CREATE TABLE IF NOT EXISTS effects(case_id TEXT PRIMARY KEY, amount INTEGER); CREATE TABLE IF NOT EXISTS audit(seq INTEGER PRIMARY KEY, event TEXT NOT NULL, digest TEXT NOT NULL);')
    def execute(self, request, grant, approval, guard, provenance, now):
        # Trusted signer must attest source; content labels supplied by callers are not authority.
        decision='DENY'; reason='unknown'; case=request.get('case','invalid')
        with sqlite3.connect(self.db) as c:
            c.execute('BEGIN IMMEDIATE')
            try:
                g=self.trust.verify(grant,'authority',now); a=self.trust.verify(approval,'approver',now)
                v=self.trust.verify(guard,'guard',now); p=self.trust.verify(provenance,'source',now)
                req_hash=digest(canonical(request)); rev=self.trust.revision
                if set(request)!=set(self.expected)|{'case','amount'} or any(request.get(k)!=val for k,val in self.expected.items()):raise Denied('request scope')
                if type(case) is not str or not case or len(case)>100 or type(request['amount']) is not int or not 0<request['amount']<=3500:raise Denied('request bound')
                if g.get('scope')!=self.expected or g.get('max_amount',0)<request['amount']:raise Denied('grant scope')
                if a.get('request_digest')!=req_hash or a.get('grant_digest')!=envelope_digest(grant) or a.get('decision')!='APPROVE':raise Denied('approval binding')
                if p.get('request_digest')!=req_hash or p.get('source')!='approved-workflow' or p.get('workload')!=self.expected['workload']:raise Denied('source binding')
                if v.get('request_digest')!=req_hash or v.get('policy')!='guard-v3-pinned-fixture' or v.get('filters')!={'injection':'COMPLETE_CLEAR','sensitive':'COMPLETE_CLEAR'}:raise Denied('guard incomplete')
                if self.expected['tool_digest'] in self.trust.quarantined:raise Denied('quarantined tool')
                if c.execute('SELECT 1 FROM effects WHERE case_id=?',(case,)).fetchone():raise Denied('replay')
                c.execute('INSERT INTO effects VALUES (?,?)',(case,request['amount']));decision='ALLOW';reason='all predicates met'
            except (Denied, ValueError, TypeError) as exc:reason=str(exc)
            prev=c.execute('SELECT digest FROM audit ORDER BY seq DESC LIMIT 1').fetchone()
            event={'case':str(case)[:100],'decision':decision,'reason':reason,'revision':self.trust.revision,'previous':prev[0] if prev else 'GENESIS'}
            raw=canonical(event);c.execute('INSERT INTO audit(event,digest) VALUES (?,?)',(raw.decode(),digest(raw)))
        return decision
    def verify_audit(self):
        prev='GENESIS'
        with sqlite3.connect(self.db) as c:
            for raw,h in c.execute('SELECT event,digest FROM audit ORDER BY seq'):
                if digest(raw.encode())!=h or json.loads(raw)['previous']!=prev:return False
                prev=h
        return True
