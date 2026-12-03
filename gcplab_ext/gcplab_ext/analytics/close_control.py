"""CFO close and release laboratory. Synthetic, single-process, no network.
Uses the original C226 metric compiler and independent aggregation via execute().
"""
from dataclasses import asdict, replace
from decimal import Decimal, ROUND_HALF_EVEN
from copy import deepcopy
from .cfo import CFO, NORTH, Refusal, make_fixture, execute, digest, parse, CATALOG

# Two approved editions; the late event becomes visible only in the second close.
# Control totals are separately specified in the fixture (not calculated from query output).
CLOSES={'2026-09': {'published':'sep-v1','restated':'sep-v2'}, '2026-10':{'published':'oct-v1'}}
CONTROLS={'sep-v1':420000,'sep-v2':428400,'oct-v1':644000}
FX={'GBP':Decimal('1'),'EUR':Decimal('0.84')}
LATE={'id':'late-001','month':'2026-09','recorded':'2026-10-04','currency':'EUR','minor':10000,'rate':'0.84','target':'bank/N1/2026-09/loans/branch'}

def converted_minor(minor,currency,rate):
    if type(minor) is not int or currency not in FX or Decimal(rate)!=FX[currency]:raise Refusal('unapproved FX')
    return int((Decimal(minor)*FX[currency]).quantize(Decimal('1'),rounding=ROUND_HALF_EVEN))

def closed_fixture(period, edition):
    if period not in CLOSES or edition not in CLOSES[period]:raise Refusal('no approved close edition')
    close=CLOSES[period][edition]
    f=make_fixture()
    # Unequal denominator and per-event price: the base ledger profit is unchanged.
    for i,r in enumerate(f['facts']):
        r['new_customers']=1+i%5
        r['service_events']=2+i%7
    if close=='sep-v2':
        target=next(r for r in f['facts'] if r['id']==LATE['target'])
        target['fees']+=converted_minor(LATE['minor'],LATE['currency'],LATE['rate'])
        f['fixture_ledger_profit_pence']['bank/2026-09']=CONTROLS[close]
    f['version']=close
    assert f['fixture_ledger_profit_pence']['bank/'+period]==CONTROLS[close]
    return f

# Bounded clarification protocol, not an NLP model. The caller supplies candidate IDs.
def clarify(candidate, p):
    if type(candidate) is not dict or set(candidate)-{'metric','period','edition','group','branch'}:raise Refusal('unknown candidate fields')
    missing=[]
    for k in ('metric','period','edition'):
        if candidate.get(k) is None:missing.append(k)
    if missing:return {'status':'CLARIFY','fields':missing}
    if candidate['metric'] not in p.metrics:raise Refusal('metric unavailable')
    if candidate['period'] not in CLOSES or candidate['edition'] not in CLOSES[candidate['period']]:raise Refusal('close unavailable')
    request={'metric':candidate['metric'],'start':candidate['period'],'end':candidate['period'],'group':candidate.get('group',[]),'branch':candidate.get('branch')}
    parse(request,p)
    return {'status':'READY','request':request,'edition':candidate['edition']}

class ReleaseService:
    """Trusted, in-memory policy and result store. Restricted users get fixed cell releases.
    No differential-privacy guarantee. Atomic only under single-threaded use.
    """
    def __init__(self):
        self.policy={p.subject:p for p in (CFO,NORTH)}
        self.pending={}; self.released={}; self.cohort_history={}; self.audit=[]
    def issue(self,subject,candidate,now):
        p=self.policy.get(subject)
        if not p:raise Refusal('unknown subject')
        c=clarify(candidate,p)
        if c['status']!='READY':return c
        q=c['request']; edition=c['edition']
        # The restricted role is confined to a predeclared, disjoint branch cell
        # and the original published close. Do not expose counts/numerators.
        restricted=p.subject!=CFO.subject
        if restricted and (q['group'] or q['branch']!=p.branches[0] or edition!='published' or q['metric']!='revenue'):
            raise Refusal('release shape outside approved cohort')
        f=closed_fixture(q['start'],edition); result=execute(f,q,p)
        if not result['rows'] or any(r['value'] is None for r in result['rows']):raise Refusal('no reportable value')
        if restricted and any(r['fact_count']<4 for r in result['rows']):raise Refusal('small cell')
        # No arbitrary prose claims accepted. Each claim binds exact group, value, unit and provenance.
        claims=[{'group':r['group'],'value':r['value'],'unit':result['unit'],'metric':q['metric'], 'period':q['start'],'edition':edition,'snapshot_sha256':result['snapshot_sha256'],'query_sha256':result['query_sha256']} for r in result['rows']]
        record={'subject':subject,'scope':digest(asdict(p)),'request':q,'edition':edition,'claims':claims,'expires':now+60,'issued':now}
        key=f"pending-{len(self.pending)+1}";self.pending[key]=deepcopy(record)
        return {'status':'PENDING','token':key}
    def draft_for_trusted_renderer(self,token):
        # INTERNAL ONLY: never a caller/model endpoint.
        return deepcopy(self.pending[token]['claims'])
    def deliver(self,subject,token,claims,now):
        record=self.pending.get(token); p=self.policy.get(subject)
        if not record or record['subject']!=subject or not p or now<record['issued'] or now>=record['expires'] or digest(asdict(p))!=record['scope']:raise Refusal('delivery authority or freshness changed')
        if digest(claims)!=digest(record['claims']):raise Refusal('report claim mismatch')
        # Recompute from immutable edition and re-authorise, not from a model-provided report.
        q=record['request']; result=execute(closed_fixture(q['start'],record['edition']),q,p)
        expected=[{'group':r['group'],'value':r['value'],'unit':result['unit'],'metric':q['metric'],'period':q['start'],'edition':record['edition'],'snapshot_sha256':result['snapshot_sha256'],'query_sha256':result['query_sha256']} for r in result['rows']]
        if digest(expected)!=digest(claims):raise Refusal('report value or provenance changed')
        # Restricted releases use a tenant-level ledger, not a per-conversation quota.
        # Single fixed published metric per branch+period; exact replay is stable.
        if p.subject!=CFO.subject:
            cell=(p.tenant,q['start'],q['branch'])
            old=self.cohort_history.get(cell); fingerprint=digest(claims)
            if old is not None and old!=fingerprint:raise Refusal('different release for fixed cell')
            self.cohort_history[cell]=fingerprint
        replay=token in self.released
        if not replay:self.audit.append({'token':token,'subject':subject,'period':q['start'],'claim_digest':digest(claims)})
        self.released[token]=digest(claims)
        public=deepcopy(claims)
        if p.subject!=CFO.subject:
            for claim in public:
                # Whole-fixture digests are internal evidence, not public fingerprints.
                claim.pop('snapshot_sha256');claim.pop('query_sha256')
        return {'status':'DELIVERED','replay':replay,'claims':public}

def demo():
    s=ReleaseService(); reports={}
    for edition in ('published','restated'):
      for metric in ('profit','cac','cost_to_serve','cost_income_ratio'):
        k=edition+'/'+metric; c={'metric':metric,'period':'2026-09','edition':edition}; p=s.issue(CFO.subject,c,1); reports[k]=s.deliver(CFO.subject,p['token'],s.draft_for_trusted_renderer(p['token']),2)['claims']
    return {'reports':reports,'late_event':LATE,'control_totals':CONTROLS,'audit':s.audit,'limits':['synthetic immutable fixture','single-process trusted store','restricted fixed cells, not differential privacy','no model or actual accounting system']}

if __name__=='__main__':
    import json
    print(json.dumps(demo(),indent=2,sort_keys=True))
