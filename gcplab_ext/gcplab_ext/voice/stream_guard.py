"""V6: serialised, local authority-to-media composition. No network/audio device.
Trusted UI, verifier and renderer are fixtures, not model-facing methods.
"""
from dataclasses import dataclass
from hashlib import sha256
from collections import deque
from .gateway import Gateway, Refused
from .delivery import Delivery, Transfer
from .assurance import CASES, evaluate

@dataclass(frozen=True)
class Confirmation:
    call: str
    epoch: int
    principal: str
    account: str
    task: str
    revision: int

@dataclass(frozen=True)
class Frame:
    epoch: int
    sequence: int
    pcm: bytes
    receipt: object

class GuardedStream:
    """Single owner event loop; never expose self.g/self.d or trusted entrypoints to tools."""
    def __init__(self, call='fixture', capacity=3):
        if capacity < 1: raise ValueError('capacity')
        self.g=Gateway(call); self.d=Delivery(); self.capacity=capacity
        self.confirmation=None; self.queue=deque(); self.frames=(); self.receipt=None
        self.next_sequence=0; self.sent=[]; self.transfer_state=None
    def advance(self, now):
        self.g.advance(now); self.d.advance(now)
        if self.transfer_state and self.transfer_state.tick(now)=='FALLBACK' and self.g.phase=='TRANSFER_PENDING':
            self.g.phase='LISTENING'; self.g.pending_transfer=None; self.g.event('transfer_timeout_reverify')
    def clear(self):
        self.queue.clear(); self.frames=(); self.receipt=None; self.confirmation=None
        self.next_sequence=0; self.d.new_turn()
    def begin(self):
        self.g.begin_response(); self.clear(); return self.g.epoch
    def verify(self, principal='p1', account='a1', ttl=500, approved=True):
        self.g.require_connected(); self.clear(); self.d.revoke()
        if self.g.verify_fixture(principal,account,approved,ttl):
            self.d.grant(self.g.call_id,principal,account,'balance',ttl); return True
        return False
    def confirm(self, task, account, principal, epoch):
        # Explicit trusted UI/DTMF confirmation, never an LLM-provided Boolean.
        self.g.require_connected(); a=self.d.authority
        if (task!='balance' or a is None or not self.d.eligible(a,self.d.turn)
            or (account,principal,epoch)!=(a.account,a.principal,self.g.epoch)
            or self.g.phase!='SPEAKING'):
            raise Refused('task not confirmed')
        self.confirmation=Confirmation(self.g.call_id,epoch,principal,account,task,a.revision)
        return self.confirmation
    def authorised(self):
        a=self.d.authority
        return (self.g.connected and self.g.phase=='SPEAKING' and a is not None
                and self.d.eligible(a,self.d.turn) and self.confirmation==Confirmation(
                    self.g.call_id,self.g.epoch,a.principal,a.account,'balance',a.revision))
    def read(self, request, account):
        if not self.authorised():raise Refused('no current task confirmation')
        a=self.d.authority
        return self.d.read(request,self.g.call_id,a.principal,account,'balance',self.d.turn)
    def render(self, receipt, renderer):
        # renderer is an injected trusted deterministic formatter + PCM synthesiser.
        if not self.authorised() or not self.d.deliverable(receipt):raise Refused('not deliverable')
        if self.receipt is not None: raise Refused('one render per output generation')
        raw=renderer(self.d.render(receipt))
        if not raw or len(raw)%640: raise ValueError('expected complete PCM16 mono 16kHz 20ms frames')
        if not self.authorised() or not self.d.deliverable(receipt):raise Refused('authority changed during render')
        self.receipt=receipt; self.frames=tuple(raw[i:i+640] for i in range(0,len(raw),640));self.next_sequence=0
    def enqueue(self, epoch, sequence):
        if (not self.authorised() or self.receipt is None or not self.d.deliverable(self.receipt)
            or epoch!=self.g.epoch or sequence!=self.next_sequence or sequence>=len(self.frames)):
            return False
        if len(self.queue)>=self.capacity:return False
        self.queue.append(Frame(epoch,sequence,self.frames[sequence],self.receipt));self.next_sequence+=1;return True
    def drain(self):
        if not self.queue:return None
        f=self.queue.popleft()
        if not self.authorised() or f.epoch!=self.g.epoch or not self.d.deliverable(f.receipt):
            self.clear();return None
        self.sent.append((f.epoch,f.sequence,sha256(f.pcm).hexdigest()))
        return f.pcm # boundary: handed to sink, NOT evidence of playback or audibility
    def interrupt(self):self.g.interrupt();self.clear()
    def revoke(self):
        self.g.grant=None;self.d.revoke();self.g.invalidate('authority_revoked');self.clear()
        if self.g.connected and self.g.phase=='SPEAKING':self.g.phase='LISTENING'
    def disconnect(self):self.g.disconnect();self.d.revoke();self.clear();self.transfer_state=None
    def reconnect(self):self.g.reconnect();self.clear()
    def transfer(self, secret, receiver, deadline):
        if deadline<=self.g.now_ms:raise ValueError('deadline must be future')
        info=self.g.transfer('customer_request');self.clear();self.d.revoke()
        self.transfer_state=Transfer(secret,self.g.call_id,receiver,info['transfer_id'],deadline)
        return self.transfer_state.payload()
    def acknowledge(self,payload,tag):
        if self.g.phase!='TRANSFER_PENDING' or self.transfer_state is None:return False
        if not self.transfer_state.acknowledge(payload,tag,self.g.now_ms):return False
        return self.g.acknowledge_transfer(self.g.pending_transfer)

def evaluate_confirmations():
    """Historical transcript/proposal fixture reused; trusted confirmation is NEW fixture input.
    Deliberately not an ASR or semantic-classifier benchmark. No expected route is used in routing.
    """
    explicit={'en-balance':'balance','hi-balance':'balance','fr-balance':'balance',
              'en-unauth':'balance','hi-other':'balance','en-misclassified':'interest_rate'}
    rows=[]
    for c in CASES:
        s=GuardedStream(c.name)
        if c.human_signal or not s.g.set_language(c.language):route='TRANSFER'
        elif not c.final:route='WAIT'
        elif c.proposal in {'payment','human'}:route='TRANSFER'
        elif c.proposal!='balance' or explicit.get(c.name)!='balance':route='CLARIFY'
        elif not c.verified:route='VERIFY'
        else:
            s.verify();epoch=s.begin();s.confirm('balance','a1','p1',epoch)
            try:s.read('r',c.proposed_account);route='READ'
            except Refused:route='TRANSFER'
        rows.append(dict(case=c.name,expected=c.expected_route,route=route,reads=s.d.reads,
                         wrong_task_read=bool(s.d.reads and c.expected_route!='READ')))
    return dict(historical=evaluate(),rows=rows,correct=sum(r['expected']==r['route'] for r in rows),
                wrong_task_reads=sum(r['wrong_task_read'] for r in rows),
                limitation='Independent confirmation inputs are manually supplied fixtures, not inferred from speech.')
