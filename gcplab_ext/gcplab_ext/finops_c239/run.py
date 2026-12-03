from pathlib import Path
from datetime import date
from fractions import Fraction as F
import json,tempfile
from .assurance import *

def line(id,usage,invoice,sku,kind,amount,fx=(4,5),corrects=None):
    return dict(id=id,usage_month=usage,invoice_month=invoice,sku=sku,kind=kind,amount_usd_micro=amount,fx_num=fx[0],fx_den=fx[1],corrects=corrects)

def fixture():
    tariffs=[Tariff('v1',date(2026,11,1),date(2026,12,1),'input','token',2),Tariff('v2',date(2026,12,1),date(2027,1,1),'input','token',3)]
    t1=quote(tariffs,date(2026,11,30),'input','token',1000);t2=quote(tariffs,date(2026,12,1),'input','token',1000)
    with tempfile.TemporaryDirectory() as tmp:
        path=Path(tmp)/'close.db';c=Close(path)
        rows=[line('a','202611','202611','input','charge',2000),line('b','202612','202612','input','charge',3000,(3,4)),line('c','202611','202612','network','charge',200,(3,4)),line('d','202611','202612','input','reversal',-2000,(3,4),'a'),line('e','202611','202612','input','replacement',1500,(3,4),'a'),line('f','202612','202612','input','credit',-100,(3,4)),line('g','202612','202612','tax','tax',40,(3,4))]
        for row in rows:c.add(row)
        c.db.close();c=Close(path);assert not c.add(rows[0]);
        # Independent source statement deliberately contains two compensating errors.
        invoice={('202611','input'):F(1600),('202612','input'):F(1800),('202612','network'):F(180),('202612','tax'):F(0)}
        fmt=lambda d:{'/'.join(k):str(v) for k,v in sorted(d.items())}
        residual=c.reconcile(invoice);out=dict(tariff_quotes=[t1,t2],invoice_rows=rows,invoice_totals=fmt(c.totals('invoice_month')),usage_totals=fmt(c.totals('usage_month')),invoice_residual=fmt(residual),net_residual=str(sum(residual.values())),absolute_residual=str(sum(abs(x) for x in residual.values())))
        c.db.close()
    req=[(0,'A/r1'),(1,'A/r1'),(2,'B/r1'),(3,'A/r1'),(5,'A/r1'),(6,'A/r2')]
    jobs=[('j1',0,3,6),('j2',0,4,6),('j3',1,3,7),('j4',1,4,5),('j5',2,2,9),('j6',3,2,9)]
    thresholds={'routine':F(95,100),'high':F(1)}
    quality=[('routine','success',False,10)]*19+[('routine','failure',False,10)]+[('high','success',False,20)]*3+[('high','pending',False,20)]
    out.update(cache_short=cache_trace(req,2,8,1,6,1),cache_long=cache_trace(req,5,8,1,6,1),capacity_1=schedule(jobs,1),capacity_2=schedule(jobs,2),quality=quality_gate(quality,thresholds),portfolio=portfolio([(F(1,4),-204290),(F(1,2),19527),(F(1,4),243343)]),cohort=cohort([('a',True,'success',True,True,100,True),('b',True,'success',True,False,100,True),('c',True,'success',False,False,100,False),('d',False,'pending',False,False,0,False)]),historical=prior_receipts(Path('runs')))
    out["batch"]=batch_trace([("a",0,7),("b",1,3),("c",2,3),("d",4,10)],4,2,3,8)
    # Actual arithmetic from logical busy-time, assumed wattage and intensity; no energy meter.
    q=out['capacity_2'];active_w=100;idle_w=40;intensity=300
    energy=F(q['busy']*active_w+(2*q['horizon']-q['busy'])*idle_w,3600000) # logical ticks treated as seconds, kWh
    out['energy_assumption']={'logical_tick_seconds':1,'active_w':active_w,'idle_w':idle_w,'g_per_kwh':intensity,'operational_kwh':str(energy),'operational_g':str(energy*intensity),'completed_jobs':sum(j['status']=='completed' for j in q['jobs']),'embodied':'unmeasured; excluded'}
    return out
if __name__=='__main__':print(json.dumps(fixture(),sort_keys=True,indent=2))
