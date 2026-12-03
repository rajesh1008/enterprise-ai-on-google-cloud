from .lab import *
from dataclasses import asdict

def run():
    k,a,b,f=fixture(); out={'scope':'synthetic local contracts, not Gemini or provider execution','search':{u.tenant+':'+u.subject:[c.source for c in k.query(u,'refund')] for u in (a,b,f)}}
    c=k.query(a,'refund');k.db.execute('DELETE FROM member');out['after_revocation']=[x.source for x in k.query(a,'refund')]
    try:k.deliver(c,[a]);out['stale_delivery']='unexpected'
    except Denied as e:out['stale_delivery']=str(e)
    ap=Approvals(Ed25519PrivateKey.from_private_bytes(bytes([3])*32));w=Workspace(k,ap);c=k.query(b,'refund');r={'id':'x','op':'send','body':k.deliver(c,[b]),'audience':[asdict(b)],'target':'draft','revision':1};s=ap.sign(r,9,1)
    out['workspace']=[w.apply(r,c,[b],s),w.apply(r,c,[b],s)]
    out['repositories']={n:run_repo(v,ok) for n,v,ok in [('baseline',BASE,True),('fixed',FIX,True),('bad',BAD,True),('unapproved',FIX,False)]}
    plan=good_plan();out['plan_digest']=review_plan(plan);plan['resource_changes'][0]['unknown']=True
    try:review_plan(plan);out['unknown_plan']='unexpected'
    except Denied as e:out['unknown_plan']=str(e)
    k.db.close();return out
if __name__=='__main__':print(json.dumps(run(),indent=2,sort_keys=True))
