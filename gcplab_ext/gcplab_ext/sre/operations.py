"""Local process-exit, bounded admission and telemetry tests. No cloud calls."""
from __future__ import annotations
import json, os, subprocess, sys, tempfile, time
from pathlib import Path
from collections import deque
from .recovery import Recovery, Crash, Denied

class Queue:
    def __init__(self,capacity,tenant_cap):
        if capacity<1 or tenant_cap<1: raise ValueError('bad capacity')
        self.capacity=capacity;self.tenant_cap=tenant_cap;self.items=deque()
    def admit(self,tenant,key,deadline,now):
        if deadline<=now:return 'EXPIRED'
        if any(k==key for _,k,_ in self.items):return 'DUPLICATE'
        if len(self.items)>=self.capacity:return 'FULL'
        if sum(t==tenant for t,_,_ in self.items)>=self.tenant_cap:return 'TENANT_FULL'
        self.items.append((tenant,key,deadline));return 'QUEUED'
    def drain_one(self,now):
        if not self.items:return None
        tenant,key,deadline=self.items.popleft()
        return (tenant,key,'ESCALATE_EXPIRED' if deadline<=now else 'DISPATCH')

def retry_decision(attempts_left, now, deadline, wait, outcome, idempotent):
    if outcome=='unknown' and not idempotent:return 'RECONCILE'
    if outcome not in ('transient','unknown'):return 'STOP'
    if attempts_left<=0 or wait<0 or now+wait>=deadline:return 'STOP'
    return 'RETRY'

def child(root,fault):
    r=Recovery(root)
    try:
        r.refund('case-1','A',1,fault);r.send_letter('case-1','A',1,fault)
    except Crash:os._exit(73) # intentional abrupt interpreter termination after injection
    os._exit(74)

def process_exit(root,fault):
    r=Recovery(root);r.admit('case-1',3500,True,'A',1)
    rc=subprocess.run([sys.executable,'-m','gcplab_ext.sre.operations','child',str(root),fault],check=False,timeout=15).returncode
    if rc!=73:raise RuntimeError(f'child exit {rc}')
    detected=time.monotonic_ns();r=Recovery(root); before=r.summary('case-1');f=r.failover('A','B',1)
    if before['phase']=='accepted':r.refund('case-1','B',f)
    if r.summary('case-1')['phase']=='refunded':r.send_letter('case-1','B',f)
    elif before['phase']=='unknown_letter' and before['letters']:r.reconcile('case-1','B',f,before['letters'][0][0])
    after=r.summary('case-1');return {'fault':fault,'child_exit':rc,'before':before,'after':after,'local_detection_to_disposition_ms':round((time.monotonic_ns()-detected)/1e6,3)}

def trace_fixture():
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import SimpleSpanProcessor
    from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
    from opentelemetry.trace import Link
    p=TracerProvider();e=InMemorySpanExporter();p.add_span_processor(SimpleSpanProcessor(e));t=p.get_tracer('halcyon.sre.local')
    with t.start_as_current_span('intake',attributes={'operation':'remediation','region':'A'}) as s:
        origin=s.get_span_context()
    with t.start_as_current_span('recovery',links=[Link(origin)],attributes={'operation':'remediation','region':'B'}) as s:
        with t.start_as_current_span('reconcile',attributes={'outcome':'unknown'}):pass
    spans={s.name:s for s in e.get_finished_spans()};result={'span_count':len(spans),'recovery_link_matches_intake':spans['recovery'].links[0].context==origin,'reconcile_parent_matches_recovery':spans['reconcile'].parent==spans['recovery'].context,'raw_ids_omitted':True};p.shutdown();return result

def experiment():
    with tempfile.TemporaryDirectory() as t:
        faults=('after_refund_commit','after_letter_effect');cases=[process_exit(Path(t)/f,f) for f in faults]
        return {'process_exit_cases':cases,'otel':trace_fixture(),'classification':'EXECUTED-LOCAL; child exits after injected exception, not kill during live transaction; actual in-memory SDK spans, no collector or cloud export'}
if __name__=='__main__':
    if len(sys.argv)>1 and sys.argv[1]=='child':child(sys.argv[2],sys.argv[3])
    else:print(json.dumps(experiment(),indent=2))
