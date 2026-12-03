"""Reproducible execution receipt; run in a fresh local directory."""
import json,sqlite3,tempfile
from pathlib import Path
from .assurance import *
from .accessibility import run as browser_run

def experiment():
    p=json.loads(POLICY.read_text());keys=fixture_keys();verdicts={}
    for scope,use,loc in [('IN_INSURER','insurance_records','IN'),('NY_INSURER','insurance_pricing','US'),('NYC_EMPLOYER','employment_screening','US'),('IL_EMPLOYER','employment_screening','US'),('CO_DEPLOYER','employment_screening','US'),('EU_CONTROLLER','customer_service','EU'),('UK_CONTROLLER','customer_service','UK')]:
        c=case(scope,use,loc);s,t,e=issue(c,p,keys);verdicts[scope]=evaluate(c,p,s,t,e)
    c=case('IN_INSURER','insurance_records','IN');s,t,e=issue(c,p,keys); e['record_location']['artifact']['statement']='tampered'; verdicts['TAMPER']=evaluate(c,p,s,t,e)
    c['paths']['backup']=['US'];s,t,e=issue(c,p,keys);verdicts['FOREIGN_BACKUP']=evaluate(c,p,s,t,e)
    with tempfile.TemporaryDirectory() as path:
        a=sqlite3.connect(Path(path)/'source.db');init(a);sample_records(a);key=keys['exit_owner'];bundle=export_bundle(a,key);rights=rights_delete(a,'t1','s1','2026-12-02');d=sqlite3.connect(Path(path)/'target.db');init(d);tombs=dict(a.execute('SELECT * FROM tombstones'));recovery=restore(bundle,key.public_key(),d,tombs);recovery['logical_export_equal']=export_bundle(a,key)['body']==export_bundle(d,key)['body'];recovery['other_tenant_preserved']=d.execute('SELECT COUNT(*) FROM records WHERE tenant="t2"').fetchone()[0]==1;a.close();d.close()
    return {'scope':'local synthetic component checks; fixture keys not independent real-world identity','policy_sha256':digest(p),'verdicts':verdicts,'fairness':fairness(fairness_fixture()),'rights':rights,'restore':recovery,'accessibility':browser_run()}
if __name__=='__main__':print(json.dumps(experiment(),indent=2,sort_keys=True))
