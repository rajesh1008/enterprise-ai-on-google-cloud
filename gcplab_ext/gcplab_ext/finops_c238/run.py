from .economics import *
from pathlib import Path
from tempfile import TemporaryDirectory

# Independent synthetic composite cost-statement fixture (provider plus internal labour); deliberately contains a late network charge and credit.
INVOICE={'input':18000,'cached':3000,'output':28800,'thought':4800,'tool':12000,'retrieval':6000,'storage_mib_hour':120,'network_mib':420,'review_second':600000,'credit':-500}

def run():
    usage={**token_usage(2000,500,700,100),'tool':1,'retrieval':1,'storage_mib_hour':10,'network_mib':2,'review_second':10}
    with TemporaryDirectory() as td:
        ledger=Ledger(Path(td)/'cost.sqlite',{d:200000 for d in DEPTS})
        for d in DEPTS:
            assert ledger.admit(d+'-1',d,'case-1',120000)
            ledger.settle(d+'-1',usage)
            ledger.verify(d,'case-1',d!='risk')
        assert ledger.admit('retail-2','retail','case-2',60000)
        ledger.unknown('retail-2')
        assert not ledger.admit('retail-3','retail','case-3',60000)
        totals=ledger.totals(); receipts=[json.loads(row[0]) for row in ledger.db.execute("SELECT usage FROM attempt WHERE state='settled' ORDER BY id")];ledger.db.close()
    residual=reconcile(receipts,INVOICE)
    shared=allocate(101,{d:1 for d in DEPTS});credits=allocate(-13,{d:1 for d in DEPTS})
    arms=[Arm('managed-large',920000,98,100,0,1600),Arm('routed-cache',610000,96,100,0,1350),Arm('cheap-all',380000,94,100,1,1000),Arm('self-hosted-batch',580000,97,100,0,3100),Arm('routed-slow',670000,96,100,0,1800)]
    return {'classification':'SYNTHETIC assumptions, executed arithmetic and local SQLite; not actual usage/prices/quality/emissions', 'usage':usage,'department_totals':totals,'invoice_fixture':INVOICE,'invoice_residual':residual,'net_residual':sum(residual.values()),'absolute_residual':sum(abs(v) for v in residual.values()),'shared_allocation':shared,'credit_allocation':credits,'allocated_cost':sum(t['cost']+shared[t['dept']]+credits[t['dept']] for t in totals),'frontier':frontier(arms),'arms':[dict(**asdict(a),eligible=a.eligible(),cost_per_verified=float(a.unit_cost)) for a in arms],'capacity':[deployment(n,20000,60000000,2000,8000,6000) for n in (5000,10000,15000,20000,30000,40000)],'business_cases':{name:business_case(100000,a,6,30,r,90000,70000) for name,a,r in [('downside',.3,.4),('base',.6,.7),('upside',.8,.9)]},'sustainability':emissions(1500,250,50,96)}
if __name__=='__main__':print(json.dumps(run(),sort_keys=True,indent=2))
