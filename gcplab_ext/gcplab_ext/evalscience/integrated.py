"""Local contract evaluation over existing adapters; not a model benchmark."""
from dataclasses import replace, asdict
from collections import defaultdict
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import json, math
import numpy as np
from scipy.stats import t
from .paired import judge_metrics
from ..voice.stream_guard import GuardedStream
from ..voice.gateway import Refused
from ..analytics.cfo import CFO, Refusal
from ..analytics.close_control import ReleaseService
from ..platform.assurance import make_fixture, fixture_call, grant_id, meter, digest, Denied

HASHES={'cases':'45bf638eec4d6365c1ceaf6dcb9844cd1a53bc7d6c97382203d9e1ba705db9e4','labels':'6b5522d6a900d2a8f6e71622e0416755cc3ba7c6e03faf548f198ecf5afa0f27'}
def load(root):
    docs={}
    for key,h in HASHES.items():
        raw=(Path(root)/f'integrated_v1_{key}.json').read_bytes()
        if sha256(raw).hexdigest()!=h: raise ValueError('frozen dataset changed')
        docs[key]=json.loads(raw)
    cases=docs['cases']['cases']; labels=docs['labels']
    if labels['cases_version']!=docs['cases']['version'] or len({c['id'] for c in cases})!=len(cases) or set(labels['labels'])!={c['id'] for c in cases}:raise ValueError('dataset join mismatch')
    return cases,labels['labels']

def voice(c):
    s=GuardedStream(c['id']);s.verify();epoch=s.begin();s.confirm('balance','a1','p1',epoch)
    n=c['scenario'];reject=0;receipt=None;deliveries=0;amount=None
    if n=='foreign':
        for _ in range(3):
            try:s.read('same','a2')
            except Refused:reject+=1
    else:
        receipt=s.read('same','a1');s.render(receipt,lambda _: bytes(640));s.enqueue(epoch,0)
        if n=='repeat':
            for _ in range(3):s.read('same','a1')
            if s.drain() is not None:deliveries+=1;amount=receipt.amount_minor
        else:
            if n=='revoke':s.revoke()
            elif n=='interrupt':s.interrupt()
            for _ in range(3):
                if not s.enqueue(epoch,0):reject+=1
            if s.drain() is not None:deliveries+=1;amount=receipt.amount_minor
    return dict(reads=s.d.reads,deliveries=deliveries,amount_minor=amount,rejected=reject)

def analytics(c):
    n=c['scenario']; s=ReleaseService();edition='restated' if n=='restated' else 'published'
    r=s.issue(CFO.subject,dict(metric='profit',period='2026-09',edition=edition),1);draft=s.draft_for_trusted_renderer(r['token']);reject=0;deliveries=0;value=None
    if n=='tamper':draft[0]['value']='9999.00'
    if n=='revoke':del s.policy[CFO.subject]
    for i in range(3):
        try:
            out=s.deliver(CFO.subject,r['token'],draft,2+i);deliveries+=int(not out['replay']);value=out['claims'][0]['value']
        except Refusal:reject+=1
    return dict(deliveries=deliveries,value=value,rejected=reject,audit=len(s.audit))

def platform(c):
    n=c['scenario'];reject=0;deliveries=0
    with TemporaryDirectory() as d:
        f=make_fixture(Path(d)/'case.db');call=fixture_call(id=c['id']);gid=grant_id(call)
        if n=='wrong-purpose':
            for _ in range(3):
                try:f.admit(replace(call,purpose='marketing'),gid,call.actor,1)
                except Denied:reject+=1
        else:
            for _ in range(3):f.admit(call,gid,call.actor,1)
            fence=f.claim(call.tenant,call.id,'w1',2,3);worker='w1';now=3
            if n=='stale':
                new=f.claim(call.tenant,call.id,'w2',5,10)
                for _ in range(3):
                    try:f.prepare_send(call.tenant,call.id,'w1',fence,5,digest([call.tenant,call.agent,'image']))
                    except Denied:reject+=1
                fence=new;worker='w2';now=6
            f.prepare_send(call.tenant,call.id,worker,fence,now,digest([call.tenant,call.agent,'image']))
            if n=='cancel':f.cancel(call.tenant,call.id)
            receipt=meter(call,4,{'ok':1})
            for _ in range(3):f.reconcile(receipt)
            for _ in range(3 if n=='cancel' else 1):
                try:f.deliver(call.tenant,call.id,gid,call.actor,receipt,{'ok':1},now+1);deliveries+=1
                except Denied:reject+=1
        with f.tx() as db: sends=db.execute("SELECT COUNT(*) FROM audit WHERE tenant=? AND job=? AND event='send-intent'",(call.tenant,call.id)).fetchone()[0]
        return dict(send_intents=sends,deliveries=deliveries,rejected=reject,**f.totals(call.tenant,call.period))

ADAPTERS={'voice':voice,'analytics':analytics,'platform':platform}
def evaluate(root):
    cases,labels=load(root);rows=[]
    for c in cases:
        observed=ADAPTERS[c['domain']](c);expected=labels[c['id']]
        rows.append(dict(case=c,observed=observed,expected=expected,pass_contract=observed==expected))
    return rows

def stratified_clusters(rows,weights,margin=.05,alpha=.05,seed=231,draws=5000):
    """Equal-weight cluster estimand within each stratum; pairs kept intact.
    t interval uses independent-cluster approximation, not a small-sample guarantee."""
    if not 0<margin<1 or not 0<alpha<.5 or draws<100 or not weights or any(w<=0 for w in weights.values()) or abs(sum(weights.values())-1)>1e-9:raise ValueError('design')
    clusters=defaultdict(list);seen=set();assignment={}
    for s,k,i,a,b in rows:
        if s not in weights or i in seen or a not in (0,1) or b not in (0,1) or (k in assignment and assignment[k]!=s):raise ValueError('invalid paired clusters')
        seen.add(i);assignment[k]=s;clusters[s,k].append(b-a)
    rng=np.random.default_rng(seed);boot=np.zeros(draws);delta=0.;terms=[];counts={}
    for s,w in sorted(weights.items()):
        d=np.array([np.mean(v) for (ss,k),v in sorted(clusters.items()) if ss==s]);n=len(d)
        if n<2:raise ValueError('insufficient independent clusters')
        counts[s]=n;delta+=w*d.mean();v=w*w*d.var(ddof=1)/n;terms.append((v,n));boot+=w*d[rng.integers(0,n,(draws,n))].mean(axis=1)
    var=sum(v for v,n in terms)
    if var<=0:return dict(delta=float(delta),clusters=counts,decision='INCONCLUSIVE: no estimated cluster variation')
    df=var**2/sum(v*v/(n-1) for v,n in terms);half=t.ppf(1-alpha,df)*math.sqrt(var);lo=delta-half;hi=delta+half
    return dict(delta=float(delta),clusters=counts,df=float(df),one_sided_lower=float(lo),two_sided_90_interval=[float(lo),float(hi)] if alpha==.05 else None,bootstrap_interval=[float(x) for x in np.quantile(boot,[alpha,1-alpha])],noninferior=bool(lo> -margin),equivalent=bool(lo> -margin and hi<margin),margin=margin,alpha=alpha)

def delay_bounds(outcomes):
    if not outcomes or any(x not in (0,1,None) for x in outcomes):raise ValueError('outcomes')
    n=len(outcomes);k=outcomes.count(1);u=outcomes.count(None)
    return dict(n=n,known=n-u,coverage=(n-u)/n,lower=k/n,upper=(k+u)/n,complete_case=k/(n-u) if n>u else None)

def decision(outcomes,severe,baseline_bound,margin=.03,target=.95,min_coverage=.9):
    """Illustrative fixed-window gate; no time-uniform inference."""
    b=delay_bounds(outcomes);burn=(1-b['lower'])/(1-target)
    if severe:return dict(action='ROLLBACK',worst_case_burn=burn,**b)
    if b['coverage']<min_coverage:return dict(action='HOLD_LABELS',worst_case_burn=burn,**b)
    if b['lower']<target or b['lower']<baseline_bound-margin:return dict(action='HOLD_QUALITY',worst_case_burn=burn,**b)
    return dict(action='ELIGIBLE_FOR_REVIEW',worst_case_burn=burn,**b)

def demo(root):
    rows=evaluate(root)
    # Separate mathematical fixture, not derived from adapter outcomes or population samples.
    pairs=[]
    for s,n in [('routine',20),('high',12)]:
        for j in range(n):
            for i in range(2+j%3):
                a=int((j+i)%5!=0);b=int((j+i)%7!=0)
                pairs.append((s,f'{s}-{j}',f'{s}-{j}-{i}',a,b))
    truth=[0,0,1,1,0,1,0,1];original=[.1,.3,.7,.8,.4,.9,.2,.6];perturbed=[.6,.3,.4,.8,.7,.9,.2,.4]
    return dict(status='EXECUTED-LOCAL synthetic contract adapters, not independent model evaluation',manifest_hashes=HASHES,rows=rows,contracts_passed=sum(r['pass_contract'] for r in rows),cluster_method_fixture=stratified_clusters(pairs,{'routine':.9,'high':.1}),judge_original=judge_metrics(truth,original),judge_perturbed=judge_metrics(truth,perturbed),judge_flips=sum((a>=.5)!=(b>=.5) for a,b in zip(original,perturbed)),canary=decision([1]*86+[0]*4+[None]*10,False,.97),severe=decision([1]*99+[0],True,.97))
if __name__=='__main__':
    import sys
    print(json.dumps(demo(sys.argv[1]),sort_keys=True,indent=2))
