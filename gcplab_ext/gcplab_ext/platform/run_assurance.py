"""Deterministic local receipt for the second platform lab; no remote invocations."""
from pathlib import Path
from tempfile import TemporaryDirectory
from dataclasses import asdict
import json
from .assurance import (make_fixture, fixture_call, grant_id, digest, meter, ROUTES,
    DEPARTMENTS, Denied, allocate_shared, deficit_schedule)


def run():
    with TemporaryDirectory() as d:
        f=make_fixture(Path(d)/'assurance.db');rejections=[]
        def reject(label,fn):
            try:fn()
            except Denied as exc:rejections.append({'case':label,'reason':str(exc)})
            else:raise AssertionError(label)
        def admit(c):return f.admit(c,grant_id(c),c.actor,1)
        def send(c,worker,token,now):return f.prepare_send(c.tenant,c.id,worker,token,now,digest([c.tenant,c.agent,'image']))
        # Two agents in each department, each using three distinct route types.
        calls={};queues={};weights={}
        for i,t in enumerate(DEPARTMENTS):
            queues[t]=[];weights[t]=1+i%2
            for j,route in enumerate(ROUTES):
                units=3+j*2;c=fixture_call(t,route,route,units=units);admit(c);calls[t,route]=c;queues[t].append((route,units))
        order=deficit_schedule(queues,weights,4);settled=[]
        for t,j,units in order:
            c=calls[t,j];token=f.claim(t,j,'worker',2,10);send(c,'worker',token,3)
            result={'tenant':t,'route':j,'fixture':'ok'};r=meter(c,units-1,result);amount=f.reconcile(r)
            assert f.deliver(t,j,grant_id(c),c.actor,r,result,4)==result
            settled.append({'tenant':t,'route':j,'predicted_units':units,'actual_units':units-1,'micro_gbp':amount})
        direct={t:f.totals(t,'P1')['spent'] for t in DEPARTMENTS}
        shared=allocate_shared(101,direct);credits=allocate_shared(-13,direct)
        allocated={t:direct[t]+shared[t]+credits[t] for t in DEPARTMENTS}
        assert sum(allocated.values())==sum(direct.values())+101-13
        # A separate obligation crosses the close, with a reclaimed pre-send lease.
        c=fixture_call('retail','boundary',units=10);admit(c)
        old=f.claim(c.tenant,c.id,'w1',5,2);new=f.claim(c.tenant,c.id,'w2',7,5)
        reject('stale worker',lambda:send(c,'w1',old,7));send(c,'w2',new,8)
        f.close_period(c.tenant,'P1');f.open_period(c.tenant,'P2',500)
        before=f.totals(c.tenant,'P1');f.cancel(c.tenant,c.id)
        reject('unknown cannot be reclaimed',lambda:f.claim(c.tenant,c.id,'w3',13,3))
        reject('closed admission',lambda:admit(fixture_call('retail','new-old')))
        new_call=fixture_call('retail','new','mcp',period='P2');admit(new_call)
        receipt=meter(c,7,'done');f.reconcile(receipt)
        assert f.reconcile(receipt)==14
        reject('cancelled result',lambda:f.deliver(c.tenant,c.id,grant_id(c),c.actor,receipt,'done',9))
        reject('conflicting receipt',lambda:f.reconcile(meter(c,8,'done')))
        after=f.totals(c.tenant,'P1');assert before['reserved']==20 and after['reserved']==0 and after['spent']==before['spent']+14
        q={'a':[(str(i),3) for i in range(100)],'b':[(str(i),5) for i in range(100)]};drr=deficit_schedule(q,{'a':1,'b':2},10);prefix=drr[:60]
        return {'classification':'EXECUTED-LOCAL: actual SQLite/Ed25519; synthetic contracts, signed fixture evidence, no provider or external effects',
                'departments':list(DEPARTMENTS),'agents':12,'release_documents':12,'delegations':18,'settled_jobs':settled,'order':order,
                'direct_micro_gbp':direct,'shared_pool':101,'shared_allocation':shared,'credit_pool':-13,'credit_allocation':credits,'allocated_total':allocated,
                'allocation_conservation':sum(allocated.values()),'rollover':{'before':before,'after':after,'P2':f.totals('retail','P2'),'old_fence':old,'new_fence':new},
                'drr_saturated_prefix_60':{t:sum(cost for name,_,cost in prefix if name==t) for t in q},'expected_denials':rejections,
                'limitations':['actual authenticated identities absent; controller/worker input trusted','evaluation and workload digests are synthetic; public fixture signing seeds','single SQLite database; no sink fencing or external call','scheduler uses estimated scalar capacity and fixed finite queues','no real provider, SDK, MCP/A2A transport, network or billing export']}
if __name__=='__main__':print(json.dumps(run(),indent=2,sort_keys=True))
