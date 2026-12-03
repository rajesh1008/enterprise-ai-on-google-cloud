"""Local synthetic governance assurance. Not an authoritative legal engine.
Trust keys, decision facts, purposes and dates are inputs from a test harness.
Production key custody, identity and independently observed data paths are out of scope.
"""
from datetime import date
from hashlib import sha256
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.exceptions import InvalidSignature
from pathlib import Path
from collections import defaultdict
import json, math, sqlite3

POLICY = Path(__file__).with_name('policy.json')
PATHS = {'inference','retrieval','memory','logs','evaluation','backup','support','keys'}

def canon(obj):
    return json.dumps(obj, sort_keys=True, separators=(',', ':'), ensure_ascii=False, allow_nan=False).encode('utf-8')

def digest(data):
    return sha256(data if isinstance(data, bytes) else canon(data)).hexdigest()

def fixture_keys():
    # Deliberately public fixture-only keys; never use as production credentials.
    return {r: Ed25519PrivateKey.from_private_bytes(sha256(('C237-fixture:'+r).encode()).digest())
            for r in ('policy_owner','legal_reviewer','risk_reviewer','exit_owner')}

def sign(key, kind, body):
    return key.sign(canon({'kind':kind,'body':body})).hex()

def verified(key, kind, body, sig):
    try:
        key.verify(bytes.fromhex(sig),canon({'kind':kind,'body':body}))
        return True
    except (ValueError,TypeError,InvalidSignature,AttributeError):
        return False

def evaluate(case, policy, signature, trust, evidence, *, revoked=frozenset()):
    """Only declared facts and signed receipt contents; no inference of jurisdiction."""
    try:
        if not verified(trust['policy_owner'],'policy',policy,signature) or 'policy_owner' in revoked:
            return {'decision':'HOLD','reasons':['policy_signature_or_revocation']}
        when=date.fromisoformat(case['date']); reasons=[]
        if not date.fromisoformat(policy['reviewed']) <= when < date.fromisoformat(policy['expires']):
            reasons.append('stale_policy')
        scopes=case['scopes']; active=[]; prepare=[]
        if not isinstance(scopes,list) or not scopes or len(scopes)!=len(set(scopes)) or not case['scope_reviewed']:
            reasons.append('scope_unreviewed')
        requirements={'impact_assessment':'risk_reviewer','applicability':'legal_reviewer','contest_route':'risk_reviewer'}
        for scope in scopes:
            matches=[r for r in policy['rules'] if r['scope']==scope and r['use']==case['use']]
            if not matches: reasons.append('unmapped_scope:'+scope)
            for r in matches:
                if when>=date.fromisoformat(r['effective']):
                    active.append(r['id']); requirements.update(r['evidence'])
                else:
                    prepare.append(r['id']); requirements.update({'transition_'+r['id']:'legal_reviewer'})
        paths=case['paths']; allowed=set(case['approved_locations'])
        if set(paths)!=PATHS or not allowed: reasons.append('incomplete_location_inventory')
        for p,locations in paths.items():
            if not isinstance(locations,list) or not locations or not set(locations)<=allowed:
                reasons.append('location:'+p)
        if 'IN_INSURER' in scopes and case['use']=='insurance_records':
            # Halcyon internal stricter requirement for all listed paths; storage obligation is narrower.
            if any(set(paths.get(p,[]))!={'IN'} for p in ('retrieval','memory','backup')):
                reasons.append('insurance_record_location')
        if case['automated_significant'] and not case['meaningful_review']:
            reasons.append('human_review_internal_policy')
        if case['external_transfer']:
            requirements['transfer_assessment']='legal_reviewer'
            if not case['transfer_mechanism_reviewed']: reasons.append('transfer_unreviewed')
        binding=digest({'case':case,'policy':digest(policy)})
        for name,role in sorted(requirements.items()):
            item=evidence.get(name,{})
            body=item.get('body',{})
            if (role in revoked or body.get('role')!=role or body.get('name')!=name
                or body.get('binding')!=binding or body.get('status')!='approved'
                or not isinstance(body.get('artifact_sha256'),str)
                or not isinstance(item.get('artifact'),dict)
                or body['artifact_sha256']!=digest(item['artifact'])
                or len(body['artifact_sha256'])!=64
                or any(c not in '0123456789abcdef' for c in body['artifact_sha256'])
                or date.fromisoformat(body.get('expires','1900-01-01'))<=when
                or not verified(trust[role],'evidence',body,item.get('sig'))):
                reasons.append('evidence:'+name)
        return {'decision':'HOLD' if reasons else 'LOCAL_POLICY_PASS','reasons':sorted(set(reasons)),
                'active':sorted(active),'prepare':sorted(prepare),'requirements':requirements,'binding':binding}
    except (KeyError,TypeError,ValueError,AttributeError,OverflowError):
        return {'decision':'HOLD','reasons':['invalid_contract']}

def case(scope,use,location):
    return {'date':'2026-12-02','scopes':[scope],'use':use,'scope_reviewed':True,
            'paths':{p:[location] for p in sorted(PATHS)},'approved_locations':[location],
            'automated_significant':True,'meaningful_review':True,'external_transfer':False,
            'transfer_mechanism_reviewed':False}

def issue(case,policy,keys):
    sig=sign(keys['policy_owner'],'policy',policy); trust={r:k.public_key() for r,k in keys.items()}
    needs=evaluate(case,policy,sig,trust,{})
    evidence={}
    for name,role in needs['requirements'].items():
        artifact={'fixture_evidence':name,'case':needs['binding'],'statement':'Synthetic reviewer assertion; not independent real-world proof'}
        body={'name':name,'role':role,'binding':needs['binding'],'status':'approved','expires':'2027-01-01',
              'artifact_sha256':digest(artifact)}
        evidence[name]={'body':body,'sig':sign(keys[role],'evidence',body),'artifact':artifact}
    return sig,trust,evidence

def fairness(rows, threshold=.5, min_group=20):
    groups=defaultdict(list)
    seen=set()
    for row in rows:
        ident,group,y,p=row
        if ident in seen or y not in (0,1,None) or not isinstance(p,(int,float)) or not math.isfinite(p) or not 0<=p<=1:
            raise ValueError('invalid or duplicate observation')
        seen.add(ident); groups[group].append((y,p))
    out={}
    for g,items in sorted(groups.items()):
        n=len(items); known=[(y,p) for y,p in items if y is not None]
        pos=sum(y==1 for y,p in known); neg=len(known)-pos
        tp=sum(y==1 and p>=threshold for y,p in known); fp=sum(y==0 and p>=threshold for y,p in known)
        selected=sum(p>=threshold for y,p in items)
        out[g]={'n':n,'selected':selected,'selection_rate':selected/n,'positive_labels':pos,'negative_labels':neg,
                'tpr':tp/pos if pos else None,'fpr':fp/neg if neg else None,'missing_labels':n-len(known),
                'brier':sum((p-y)**2 for y,p in known)/len(known) if known else None,
                'sufficient_for_internal_review': n>=min_group and len(known)==n and pos>0 and neg>0}
    rates=[v['selection_rate'] for v in out.values() if v['sufficient_for_internal_review']]
    ratio=min(rates)/max(rates) if len(rates)>=2 and max(rates)>0 else None
    return {'groups':out,'selection_rate_ratio_eligible_groups':ratio,
            'decision':'HOLD' if any(not v['sufficient_for_internal_review'] for v in out.values()) or ratio is None or ratio<.8 else 'LOCAL_METRIC_GATE_PASS'}

def fairness_fixture():
    # Imposed labelled outcomes and scores; not model or population observations.
    rows=[]
    for g,counts in [('A',(48,12,12,28)),('B',(12,18,8,12)),('C',(1,0,0,2))]:
        for (y,p),count in zip(((1,.8),(1,.2),(0,.8),(0,.2)),counts):
            start=len(rows); rows.extend((f'{g}-{start+i}',g,y,p) for i in range(count))
    rows.append(('D-1','D',None,.9)); return rows

# Portable, bounded neutral SQLite domain: no model weights, external effects or network.
# A separately trusted current tombstone ledger must survive a stale restore.
SCHEMA='''CREATE TABLE records(id TEXT PRIMARY KEY,tenant TEXT NOT NULL,subject TEXT NOT NULL,
kind TEXT NOT NULL,payload TEXT NOT NULL,retain_until TEXT NOT NULL,hold INTEGER NOT NULL CHECK(hold IN (0,1)));
CREATE TABLE tombstones(id TEXT PRIMARY KEY, deleted_at TEXT NOT NULL);'''

def init(db):
    db.executescript(SCHEMA)

def rights_delete(db,tenant,subject,when):
    current=date.fromisoformat(when); retained=[]; deleted=[]
    with db:
        for ident,until,hold in db.execute('SELECT id,retain_until,hold FROM records WHERE tenant=? AND subject=? ORDER BY id',(tenant,subject)).fetchall():
            if hold or current<date.fromisoformat(until): retained.append(ident); continue
            db.execute('INSERT INTO tombstones VALUES (?,?)',(ident,when)); db.execute('DELETE FROM records WHERE id=?',(ident,)); deleted.append(ident)
    return {'retained':retained,'deleted':deleted}

def export_bundle(db,key):
    rows=[list(r) for r in db.execute('SELECT * FROM records ORDER BY id')]
    tombs=[list(r) for r in db.execute('SELECT * FROM tombstones ORDER BY id')]
    body={'schema':'halcyon-neutral-v1','records':rows,'tombstones':tombs}
    manifest={'schema':body['schema'],'sha256':digest(body),'record_count':len(rows),'tombstone_count':len(tombs)}
    return {'body':body,'manifest':manifest,'sig':sign(key,'exit',manifest)}

def restore(bundle, key, destination, current_tombstones):
    body=bundle['body']; m=bundle['manifest']
    if not verified(key,'exit',m,bundle['sig']) or m['sha256']!=digest(body) or m['schema']!=body['schema'] or body['schema']!='halcyon-neutral-v1':
        raise ValueError('invalid portable bundle')
    if m['record_count']!=len(body['records']) or m['tombstone_count']!=len(body['tombstones']): raise ValueError('wrong counts')
    if destination.execute('SELECT COUNT(*) FROM records').fetchone()[0] or destination.execute('SELECT COUNT(*) FROM tombstones').fetchone()[0]: raise ValueError('destination not empty')
    tombs=dict(body['tombstones']); tombs.update(current_tombstones)
    if len({row[0] for row in body['records']})!=len(body['records']): raise ValueError('duplicate record')
    suppressed=[]
    with destination:
        for ident,when in sorted(tombs.items()): destination.execute('INSERT INTO tombstones VALUES (?,?)',(ident,when))
        for row in body['records']:
            if row[0] in tombs: suppressed.append(row[0]); continue
            destination.execute('INSERT INTO records VALUES (?,?,?,?,?,?,?)',row)
    return {'restored':destination.execute('SELECT COUNT(*) FROM records').fetchone()[0],'suppressed':suppressed,
            'integrity':destination.execute('PRAGMA integrity_check').fetchone()[0]}

def sample_records(db):
    rows=[('r1','t1','s1','policy','policy-1','2035-01-01',0),('r2','t1','s1','chat','transient','2026-01-01',0),
          ('r3','t1','s1','complaint','hold','2026-01-01',1),('r4','t2','s1','chat','different tenant','2026-01-01',0)]
    with db: db.executemany('INSERT INTO records VALUES (?,?,?,?,?,?,?)',rows)
