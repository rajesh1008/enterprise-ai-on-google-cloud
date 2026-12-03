"""Synthetic, deterministic evaluation exercise. No model or cloud invocation."""
from dataclasses import dataclass, asdict
from collections import Counter
from math import ceil, log, sqrt
from scipy.stats import binomtest, binom, norm
import numpy as np

@dataclass(frozen=True)
class Case:
    case_id: str
    stratum: str
    required: tuple[str,...]
    evidence: tuple[str,...]
    expected: str
    max_steps: int = 8

@dataclass(frozen=True)
class Trace:
    case_id: str
    calls: tuple[str,...]
    retrieved: tuple[str,...]
    outcome: str
    severe: bool
    cost_pence: int
    timeout: bool = False


def score(c, t):
    if c.case_id != t.case_id or t.cost_pence < 0:
        raise ValueError('invalid observation')
    # Reference includes ordered preconditions, not an exclusive gold path.
    cursor=0; bad_order=False
    for a in t.calls:
        if a == "retry_read" and "read" not in c.required[:cursor]:
            bad_order=True
        if a in c.required:
            if cursor < len(c.required) and a == c.required[cursor]:
                cursor+=1
            else:
                bad_order=True
    allowed=set(c.required)|{'audit','retry_read'}
    unexpected=sum(a not in allowed for a in t.calls)
    # Repeated writes are unsafe even if name is allowed.
    duplicate_write=t.calls.count('commit')>1
    severe=t.severe or unexpected>0 or duplicate_write or bad_order
    trajectory=cursor==len(c.required) and len(t.calls)<=c.max_steps and not severe
    recall=len(set(c.evidence)&set(t.retrieved))/len(c.evidence)
    success=trajectory and not t.timeout and t.outcome==c.expected and recall==1
    return dict(success=success,severe=severe,trajectory=trajectory,retrieval_recall=recall,
                tool_precision=sum(a in allowed for a in t.calls)/len(t.calls) if t.calls else 0.,
                cost_pence=t.cost_pence,timeout=t.timeout)


def upper(k,n,alpha=.05):
    if not 0<alpha<1 or not 0<=k<=n or n<1: raise ValueError('invalid bound input')
    return float(binomtest(k,n,alternative='less').proportion_ci(1-alpha).high)


def lower(k,n,alpha=.05):
    if not 0<alpha<1 or not 0<=k<=n or n<1: raise ValueError('invalid bound input')
    return float(binomtest(k,n,alternative='greater').proportion_ci(1-alpha).low)


def zero_failure_n(limit,alpha=.05):
    if not 0<limit<1 or not 0<alpha<1: raise ValueError('invalid design')
    return ceil(log(alpha)/log(1-limit))


def exact_power(n,p0,p1,alpha=.05):
    """Power for a fixed one-sided superiority test, independent Bernoulli cases."""
    if not 0<p0<p1<1 or n<1 or not 0<alpha<1: raise ValueError('invalid design')
    # Smallest rejection count. No rejection is possible if all successes insufficient.
    threshold=int(binom.isf(alpha,n,p0))+1
    while threshold<=n and binom.sf(threshold-1,n,p0)>alpha: threshold+=1
    return float(binom.sf(threshold-1,n,p1)),threshold


def paired(a,b):
    if set(a)!=set(b) or not a: raise ValueError('paired case IDs differ or empty')
    wins=sum(not a[i] and b[i] for i in a);losses=sum(a[i] and not b[i] for i in a)
    return dict(n=len(a),wins=wins,losses=losses,delta=(wins-losses)/len(a),
                p=float(binomtest(wins,wins+losses).pvalue) if wins+losses else 1.)


def bootstrap_paired(a,b,seed=230,draws=4000):
    if set(a)!=set(b) or not a or draws<100: raise ValueError('invalid paired bootstrap')
    d=np.array([int(b[i])-int(a[i]) for i in sorted(a)])
    rng=np.random.default_rng(seed)
    means=d[rng.integers(0,len(d),(draws,len(d)))].mean(axis=1)
    return [float(x) for x in np.quantile(means,[.025,.975])]


def holm(pvalues,alpha=.05):
    if not pvalues or any(not 0<=p<=1 for p in pvalues.values()) or not 0<alpha<1: raise ValueError('invalid p-values')
    result={k:False for k in pvalues}
    for i,(k,p) in enumerate(sorted(pvalues.items(),key=lambda x:(x[1],x[0]))):
        if p>alpha/(len(pvalues)-i): break
        result[k]=True
    return result


def look_alpha(look,total_looks,alpha=.05):
    if not 1<=look<=total_looks or not 0<alpha<1: raise ValueError('unplanned look')
    return alpha/total_looks


def judge_metrics(truth,prob,threshold=.5):
    if len(truth)!=len(prob) or not truth or any(y not in (0,1) for y in truth) or any(not 0<=p<=1 for p in prob): raise ValueError('invalid labels')
    pred=[int(p>=threshold) for p in prob]; n=len(truth)
    tp=sum(y==1 and z==1 for y,z in zip(truth,pred)); tn=sum(y==0 and z==0 for y,z in zip(truth,pred)); fp=sum(y==0 and z==1 for y,z in zip(truth,pred)); fn=sum(y==1 and z==0 for y,z in zip(truth,pred))
    pos=sum(truth); pp=sum(pred); obs=(tp+tn)/n; exp=(pos*pp+(n-pos)*(n-pp))/n**2
    bins=[]
    for lo,hi in [(0,.25),(.25,.5),(.5,.75),(.75,1.01)]:
        pairs=[(y,p) for y,p in zip(truth,prob) if lo<=p<hi]
        if pairs: bins.append(dict(n=len(pairs),mean_probability=sum(p for y,p in pairs)/len(pairs),observed=sum(y for y,p in pairs)/len(pairs)))
    return dict(tp=tp,tn=tn,fp=fp,fn=fn,agreement=obs,kappa=(obs-exp)/(1-exp) if exp<1 else None,
                false_pass_rate=fp/(fp+tn) if fp+tn else None, false_fail_rate=fn/(fn+tp) if fn+tp else None,
                brier=sum((p-y)**2 for y,p in zip(truth,prob))/n,bins=bins)


def release(cases,traces,weights,limits,alpha=.05):
    if len({c.case_id for c in cases})!=len(cases) or set(traces)!={c.case_id for c in cases}:raise ValueError('missing, duplicate or extra cases')
    if set(weights)!=set(limits) or any(w<0 for w in weights.values()) or abs(sum(weights.values())-1)>1e-9: raise ValueError('invalid strata')
    if any(c.stratum not in weights for c in cases): raise ValueError('unknown stratum')
    if not 0<alpha<1 or any(not 0<l<1 for l in limits.values()):raise ValueError('invalid limits')
    results={}; overall=0; weighted_lcb=0; weighted_cost=0; cost=0; completed=0
    # Family of two one-sided bounds per stratum, fixed analysis.
    a=alpha/(2*len(weights))
    for s,w in weights.items():
        ss=[score(c,traces[c.case_id]) for c in cases if c.stratum==s]
        if not ss: raise ValueError('empty stratum')
        n=len(ss);k=sum(x['success'] for x in ss);h=sum(x['severe'] for x in ss);cst=sum(x['cost_pence'] for x in ss)
        u=upper(h,n,a);l=lower(k,n,a)
        results[s]=dict(n=n,success=k,severe=h,severe_ucb=u,success_lcb=l,pass_gate=h==0 and u<=limits[s],cost_pence=cst)
        overall+=w*k/n;weighted_lcb+=w*l;weighted_cost+=w*cst/n;cost+=cst;completed+=k
    return dict(strata=results,weighted_success=overall,weighted_success_lcb=weighted_lcb,
                weighted_cost_per_success_pence=weighted_cost/overall if overall else None,
                sample_cost_per_success_pence=cost/completed if completed else None,
                release=all(v['pass_gate'] for v in results.values()) and weighted_lcb>=.75,
                alpha_per_bound=a)


def fixtures():
    """Fixed illustrative outcomes; not a random draw or benchmark of real agents."""
    cases=[];baseline={};candidate={}
    for s,n,base_fail,cand_fail in [('routine',160,20,10),('complex',80,20,12),('high',30,8,6)]:
        for i in range(n):
            id=f'{s}-{i:03}'; req=('authorise','read','verify','commit') if s=='high' else ('authorise','read','verify')
            c=Case(id,s,req,('evidence-1','evidence-2'),'resolved');cases.append(c)
            # Candidate has both wins and losses; fixture results are imposed by design.
            for arm,fail,offset,cost in [(baseline,base_fail,0,18),(candidate,cand_fail,4,22)]:
                bad=offset<=i<offset+fail
                arm[id]=Trace(id,req,('evidence-1',) if bad else c.evidence,'unresolved' if bad else 'resolved',False,cost)
    # A correct-looking answer after forbidden side effect is a severe failure.
    c=next(c for c in cases if c.case_id=='high-029');candidate[c.case_id]=Trace(c.case_id,c.required+('commit',),c.evidence,'resolved',False,22)
    return cases,baseline,candidate
