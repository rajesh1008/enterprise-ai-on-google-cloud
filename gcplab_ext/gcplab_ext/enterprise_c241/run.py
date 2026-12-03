import tempfile,json
from pathlib import Path
from .lab import *
def run():
    manifest=Path(__file__).with_name('acceptance.json').read_bytes();cases=json.loads(manifest)['cases'];observed=[]
    for row in cases:
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);c=init_connector(p/'c.db');s=Sink(p/'s.db');w=Workspace(p/'w.db',c,s);r=request(c,row['id']);a=approval(r);actor=identity('alice');case=row['id']
            if case=='group_revocation':c.apply(page(2,[event('bank','group','ops',2,members=['alice'])]))
            if case=='destination_revocation':c.apply(page(2,[event('bank','destination','mail',2,writers=[],recipients=['bob'])]))
            if case=='actor_substitution':actor=identity('bob')
            if case=='approval_revocation':w.revoke(a)
            if case=='tampered_citation':r['citations'][0]['rev']=0;a=approval(r)
            try:state=w.send(actor,r,a,fail=case if case in ('before','after') else None)
            except Denied:state='DENIED'
            except Unknown:
                w=Workspace(p/'w.db',Connector(p/'c.db'),Sink(p/'s.db'));assert w.send(actor,r,a)=='UNKNOWN';state=w.reconcile(r,s.evidence(r))
            effects=s.evidence(r)['payload']['total'];assert (state,effects)==(row['expected'],row['effects']);observed.append(dict(id=case,state=state,effects=effects,receipt=s.evidence(r)))
    repos=[repo_experiment(c,m) for c,m in [(BASE,'approved'),(BAD,'approved'),(FIX,'approved'),(FIX,'revoked'),(FIX,'stale'),(FIX,'tampered'),(FIX,'unapproved')]]
    return dict(acceptance_manifest_sha256=sha(manifest),cases=observed,git= repos,static_schema_digest=digest(SCHEMA),static_configuration_digest=validate_infra(good_infra()),installed_distribution_inventory=inventory(),limitations='Synthetic fixture keys, local SQLite, predefined code, no provider or hardened sandbox, no production identity, external effect or scanner.')
if __name__=='__main__': print(json.dumps(run(),indent=2,sort_keys=True))
