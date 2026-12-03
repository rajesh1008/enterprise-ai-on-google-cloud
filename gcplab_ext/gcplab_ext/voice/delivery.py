"""Deterministic local assurance model. No network, bank data, or real credentials."""
from dataclasses import dataclass, asdict
from hashlib import sha256
import hmac, json, math
from .gateway import Refused

@dataclass(frozen=True)
class Authority:
    call: str
    principal: str
    account: str
    purpose: str
    revision: int
    expires: int

@dataclass(frozen=True)
class Receipt:
    request: str
    authority: Authority
    turn: int
    as_of: int
    amount_minor: int

class Delivery:
    def __init__(self):
        self.authority = None
        self.turn = 0
        self.now = 0
        self.revision = 0
        self.cache = {}
        self.reads = 0
    def advance(self, now):
        if now < self.now: raise ValueError('clock regression')
        self.now = now
    def grant(self, call, principal, account, purpose, ttl):
        if ttl <= 0: raise ValueError('invalid TTL')
        self.revision += 1
        self.authority = Authority(call, principal, account, purpose, self.revision, self.now+ttl)
    def revoke(self):
        self.revision += 1
        self.authority = None
    def new_turn(self):
        self.turn += 1
    def eligible(self, a, turn):
        return a is not None and a == self.authority and self.now < a.expires and turn == self.turn
    def read(self, request, call, principal, account, purpose, turn):
        a = self.authority
        if not self.eligible(a, turn) or (call,principal,account,purpose) != (a.call,a.principal,a.account,a.purpose) or purpose != 'balance':
            raise Refused('not authorised for current purpose')
        key = (call, request)
        if key in self.cache:
            r = self.cache[key]
            if r.authority != a or r.turn != turn: raise Refused('retry context changed; use a new request')
            if not self.deliverable(r): raise Refused('stale result; use a new request')
            return r
        self.reads += 1
        r = Receipt(request,a,turn,self.now,12345)
        self.cache[key] = r
        return r
    def deliverable(self,r,max_age=100):
        return (self.eligible(r.authority,r.turn) and 0 <= self.now-r.as_of <= max_age and self.cache.get((r.authority.call,r.request)) == r)
    def render(self,r):
        if not self.deliverable(r): raise Refused('delivery denied')
        return f'GBP {r.amount_minor//100}.{r.amount_minor%100:02d}'

class Transfer:
    """HMAC fixture represents a trusted receiver; production needs service identity and key lifecycle."""
    def __init__(self, secret, call, receiver, nonce, deadline):
        self.secret=secret; self.call=call; self.receiver=receiver; self.nonce=nonce; self.deadline=deadline; self.state='PENDING'
    def payload(self):
        return {'call':self.call,'receiver':self.receiver,'nonce':self.nonce,'status':'ACCEPTED','deadline':self.deadline}
    def acknowledge(self,payload,tag,now):
        if self.state!='PENDING': return False
        if now>=self.deadline:
            self.state='FALLBACK';return False
        canonical=json.dumps(payload,sort_keys=True,separators=(',',':')).encode()
        if payload!=self.payload() or not hmac.compare_digest(hmac.new(self.secret,canonical,'sha256').hexdigest(),tag):return False
        self.state='TRANSFERRED';return True
    def tick(self,now):
        if self.state=='PENDING' and now>=self.deadline:self.state='FALLBACK'
        return self.state

def cosine(a,b):
    if len(a)!=len(b) or not a or not all(math.isfinite(x) for x in (*a,*b)): raise ValueError('bad vector')
    denom=math.sqrt(sum(x*x for x in a)*sum(y*y for y in b))
    if not denom:raise ValueError('zero vector')
    return sum(x*y for x,y in zip(a,b))/denom

@dataclass(frozen=True)
class Evidence:
    id:str
    modality:str
    vector:tuple
    tenant:str
    revision:int
    expires:int
    locator:str
    digest:str
    model:str='fixture-v1'

def retrieve(query,items,tenant,revision,now,k=2,model='fixture-v1'):
    if k<1:raise ValueError('k')
    eligible=[x for x in items if x.tenant==tenant and x.revision==revision and now<x.expires and x.model==model]
    return sorted(eligible,key=lambda x:(-cosine(query,x.vector),x.id))[:k]

@dataclass(frozen=True)
class Screen:
    version:int
    origin:str
    controls:tuple

class Sandbox:
    def __init__(self):self.screen=Screen(1,'halcyon.invalid',('open_statement','submit_payment'));self.opened=False
    def act(self,version,origin,target,task):
        if (version,origin)!=(self.screen.version,self.screen.origin) or origin!='halcyon.invalid':raise Refused('stale or foreign screen')
        if target not in self.screen.controls or (task,target)!=('statement','open_statement'):raise Refused('outside read-only task')
        self.opened=True;self.screen=Screen(version+1,origin,('close_statement',));return {'statement_open':self.opened,'version':self.screen.version}

def pcm_frames(raw,rate=16000,ms=20):
    if rate<=0 or ms<=0 or rate*ms%1000 or len(raw)%2:raise ValueError('invalid PCM framing')
    width=rate*ms//1000*2
    return [raw[i:i+width] for i in range(0,len(raw)-len(raw)%width,width)],raw[len(raw)-len(raw)%width:]
