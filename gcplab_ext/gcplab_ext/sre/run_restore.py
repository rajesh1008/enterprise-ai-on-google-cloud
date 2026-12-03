"""Run actual local experiments; timings are observations, not cloud RTO/RPO."""
from pathlib import Path
import tempfile,json,time
from .restore import restore_fixture, stale_race, interrupted_transaction
from .durable_queue import DurableQueue

def metric_fixture():
    from opentelemetry.sdk.metrics import MeterProvider
    from opentelemetry.sdk.metrics.export import InMemoryMetricReader
    from opentelemetry.sdk.metrics.view import View
    from importlib.metadata import version
    reader=InMemoryMetricReader();p=MeterProvider(metric_readers=[reader],views=[View(instrument_name='bounded',attribute_keys={'dependency','outcome'})]);m=p.get_meter('halcyon.sre.restore')
    raw=m.create_counter('raw');bounded=m.create_counter('bounded')
    for i in range(120):
        attrs={'case_id':f'synthetic-{i}','dependency':('model','ledger','retrieval')[i%3],'outcome':('ok','error')[(i//3)%2]}
        raw.add(1,attrs);bounded.add(1,attrs)
    data=reader.get_metrics_data();results={}
    for rm in data.resource_metrics:
        for sm in rm.scope_metrics:
            for metric in sm.metrics:
                points=metric.data.data_points;results[metric.name]={'points':len(points),'sum':sum(x.value for x in points),'case_id_exported':any('case_id' in x.attributes for x in points)}
    p.shutdown();return {'sdk_version':version('opentelemetry-sdk'),'metrics':results,'export':'in-memory; no collector/backend'}

def queue_fixture(path):
    q=DurableQueue(path,12,4,2,2,10)
    admitted=[q.admit(f'job-{i}',f'tenant-{i%3}',('model' if i<6 else 'ledger'),100,0) for i in range(12)]
    overflow=q.admit('extra','tenant-4','ledger',100,0)
    q=DurableQueue(path,12,4,2,2,10);start=time.monotonic_ns();claims=[]
    for _ in range(4):claims.append(q.claim(1))
    for k,f in claims:q.finish(k,f,'definite_failure' if int(k.split('-')[1])<6 else 'ok',2)
    healthy=[]
    while (r:=q.claim(3)) is not None:
        healthy.append(r[0]);q.finish(*r,'ok',3)
    blocked=q.counts(); probe=q.claim(12); q.finish(*probe,'ok',12)
    recovered=[]
    while (r:=q.claim(13)) is not None:
        recovered.append(r[0]);q.finish(*r,'ok',13)
    return {'admission':admitted,'overflow':overflow,'initial_claims':claims,'healthy_while_open':healthy,'before_probe':blocked,'probe':probe,'recovered':recovered,'final':q.counts(),'local_dispatch_exercise_ms':round((time.monotonic_ns()-start)/1e6,3)}

def run():
    with tempfile.TemporaryDirectory() as t:
        p=Path(t);return {'restore':restore_fixture(p),'race':stale_race(p/'sink.db'),'kill':interrupted_transaction(p/'kill.db'),'queue':queue_fixture(p/'queue.db'),'telemetry':metric_fixture(),'classification':'EXECUTED-LOCAL, synthetic fixtures; independent files on one host, trusted witness/controller, no actual regional replication, no live external sink or cloud.'}
if __name__=='__main__':print(json.dumps(run(),indent=2))
