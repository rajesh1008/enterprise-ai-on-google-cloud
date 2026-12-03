"""Produce deterministic evidence, not production benchmarks."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from gcplab_ext.platform.fabric import DEPARTMENTS, fixture, principal, request, Denied

def run():
    with TemporaryDirectory() as d:
        f=fixture(Path(d)/'fabric.db')
        denied=[]
        def attempt(label,p,r):
            try: f.attempt(p,r,1)
            except Denied as e: denied.append({'case':label,'reason':str(e)})
            else: raise AssertionError('expected denial: '+label)
        for t in DEPARTMENTS:
            for i,(kind,cap) in enumerate((('model','reason'),('mcp','read-case'),('a2a','review'))):
                f.attempt(principal(t),request(t,str(i),kind=kind,capability=cap),1)
        attempt('noisy neighbour fourth queued job',principal('retail'),request('retail','extra'))
        attempt('cross-tenant forged claim',principal('retail'),request('finance','foreign'))
        attempt('unapproved capability',principal('risk'),request('risk','extra',capability='wire-money'))
        order=[]; rows=[]
        for i in range(18):
            j=f.dispatch(2); t=j['tenant']; rid=j['request_id'];order.append(t)
            units=4+int(rid)+DEPARTMENTS.index(t)%2
            actual=f.settle(t,rid,units,{'tenant':t,'result':rid})
            assert f.deliver(principal(t),t,rid,{'tenant':t,'result':rid},3)['tenant']==t
            rows.append({'tenant':t,'id':rid,'units':units,'actual_micro_gbp':actual})
        assert f.dispatch(2) is None
        assert order==sorted(DEPARTMENTS)*3
        balances={t:f.accounting(t) for t in DEPARTMENTS}
        for t,b in balances.items():
            assert b['spent']==sum(r['actual_micro_gbp'] for r in rows if r['tenant']==t)
            assert b['reserved']==b['outstanding']==0
        f.attempt(principal('retail'),request('retail','large',max_units=30),4)
        attempt('budget exhausted after reservation',principal('retail'),request('retail','extra-budget',max_units=6))
        f.dispatch(5); f.mark_unknown('retail','large'); f.offboard('retail')
        before=f.accounting('retail')
        f.settle('retail','large',3,'reconciled')
        after=f.accounting('retail')
        try:f.deliver(principal('retail'),'retail','large','reconciled',6)
        except Denied:denied.append({'case':'retired tenant delivery','reason':'denied'})
        else:raise AssertionError('retired tenant delivery')
        return {'classification':'EXECUTED-LOCAL: SQLite and synthetic routes; no providers, real IAM, or protocols called',
                'departments':list(DEPARTMENTS),'initial_dispatch_order':order,'settlements':rows,'balances':balances,
                'aggregate_micro_gbp':sum(b['spent'] for b in balances.values()),'denials':denied,
                'retirement_before_reconciliation':before,'retirement_after_reconciliation':after,
                'price_basis':'hypothetical integer micro-GBP per synthetic work unit, not token price',
                'fairness_scope':'job dispatch order only; not equal GPU time or production throughput'}
if __name__=='__main__': print(json.dumps(run(),indent=2,sort_keys=True))
