"""A single-process, discrete-event model of a voice gateway.

Logical milliseconds are scenario inputs, not measured service latency. The
identity verifier and backend are synthetic stand-ins. No real data or network.
"""
from dataclasses import dataclass, field
from collections import deque
from hashlib import sha256
from json import dumps


class Refused(Exception):
    pass


@dataclass(frozen=True)
class Grant:
    principal: str
    call_id: str
    account: str
    expires_ms: int
    scope: str = 'balance:read'


@dataclass(frozen=True)
class Chunk:
    generation: int
    sequence: int
    duration_ms: int = 20


@dataclass
class Gateway:
    call_id: str
    max_buffer_ms: int = 100
    now_ms: int = 0
    epoch: int = 0
    connected: bool = True
    phase: str = 'LISTENING'
    consent: bool = False
    language: str = 'en-GB'
    grant: Grant | None = None
    buffer: deque = field(default_factory=deque)
    ledger: list = field(default_factory=list)
    completed: dict = field(default_factory=dict)
    backend_reads: int = 0
    discarded_ms: int = 0
    played_ms: int = 0
    stale_attempts: int = 0
    pending_transfer: str | None = None
    last_sequence: int = -1

    def event(self, kind, **attributes):
        self.ledger.append({'t_ms': self.now_ms, 'call': self.call_id,
                            'epoch': self.epoch, 'event': kind, **attributes})

    def advance(self, t_ms):
        if t_ms < self.now_ms:
            raise ValueError('logical time must be monotonic')
        self.now_ms = t_ms

    def require_connected(self):
        if not self.connected or self.phase in {'TRANSFER_PENDING', 'TRANSFERRED'}:
            raise Refused('call not owned by bot')

    def set_consent(self, accepted: bool):
        self.require_connected()
        self.consent = bool(accepted)
        self.event('recording_preference', accepted=self.consent)

    def record(self, frame_count: int):
        self.require_connected()
        if frame_count < 0:
            raise ValueError('invalid frame count')
        if not self.consent:
            self.event('recording_blocked')
            return 0
        # Store only a count in this lab, never any actual audio.
        self.event('recording_permitted', frame_count=frame_count)
        return frame_count

    def verify_fixture(self, principal: str, account: str, approved: bool,
                       ttl_ms: int = 1000):
        """The approved flag represents a result from a trusted verifier.

        A model is never authorised to call this method in production. A real
        verifier must establish principal-to-account entitlement independently.
        """
        self.require_connected()
        if ttl_ms <= 0 or not approved:
            self.grant = None
            self.event('verification_rejected')
            return False
        self.grant = Grant(principal, self.call_id, account, self.now_ms + ttl_ms)
        self.event('verification_accepted', expires_ms=self.grant.expires_ms)
        return True

    def set_language(self, tag):
        self.require_connected()
        if tag not in {'en-GB', 'hi-IN', 'fr-FR'}:
            self.event('language_not_supported')
            return False
        self.language = tag
        self.event('language_selected', language=tag)
        return True

    def begin_response(self):
        self.require_connected()
        # A new response always owns a fresh epoch and invalidates older output.
        self.invalidate('response_started')
        self.phase = 'SPEAKING'
        return self.epoch

    def invalidate(self, reason):
        self.discarded_ms += sum(c.duration_ms for c in self.buffer)
        self.buffer.clear()
        self.epoch += 1
        self.last_sequence = -1
        self.event(reason)

    def enqueue(self, chunk):
        if chunk.duration_ms <= 0:
            raise ValueError('nonpositive frame duration')
        if (not self.connected or self.phase != 'SPEAKING'
                or chunk.generation != self.epoch):
            self.stale_attempts += 1
            self.event('output_rejected_stale')
            return False
        if chunk.sequence <= self.last_sequence:
            self.event('output_rejected_sequence')
            return False
        if sum(c.duration_ms for c in self.buffer) + chunk.duration_ms > self.max_buffer_ms:
            self.event('playback_backpressure')
            return False
        self.buffer.append(chunk)
        self.last_sequence = chunk.sequence
        return True

    def play(self):
        if not self.connected or self.phase != 'SPEAKING' or not self.buffer:
            return None
        chunk = self.buffer.popleft()
        if chunk.generation != self.epoch:
            self.stale_attempts += 1
            return None
        self.played_ms += chunk.duration_ms
        self.event('playback', sequence=chunk.sequence)
        return chunk

    def interrupt(self):
        self.require_connected()
        self.invalidate('interruption')
        self.phase = 'LISTENING'

    def disconnect(self):
        self.invalidate('disconnect')
        self.connected = False
        self.grant = None
        self.consent = False
        self.phase = 'DISCONNECTED'

    def reconnect(self):
        if self.connected or self.phase != 'DISCONNECTED':
            raise Refused('not a disconnected call')
        self.connected = True
        self.phase = 'LISTENING'
        self.event('reconnect_requires_verification')

    def read_balance(self, request_id, principal, account, epoch, tool='balance:read'):
        self.require_connected()
        g = self.grant
        if (epoch != self.epoch or g is None or self.now_ms >= g.expires_ms
                or (g.principal, g.call_id, g.account, g.scope)
                != (principal, self.call_id, account, tool)):
            self.event('tool_refused', reason='authority_or_epoch')
            raise Refused('authority or epoch')
        # The actual endpoint, schema and account are bound to the deduplication key.
        key = (self.call_id, request_id)
        digest = sha256(dumps([principal, account, tool], separators=(',', ':')).encode()).hexdigest()
        if key in self.completed:
            old_digest, result = self.completed[key]
            if digest != old_digest:
                self.event('tool_refused', reason='request_key_conflict')
                raise Refused('key conflict')
            self.event('tool_replay')
            return result
        # Synthetic read-only account endpoint; no account details in ledger.
        self.backend_reads += 1
        result = {'balance_minor': 12345, 'currency': 'GBP', 'as_of_ms': self.now_ms}
        self.completed[key] = (digest, result)
        self.event('tool_read_completed')
        return result

    def accept_tool_result(self, epoch):
        """Playback eligibility, not rollback of an already completed operation."""
        ok = self.connected and self.phase not in {'TRANSFER_PENDING', 'TRANSFERRED'} and epoch == self.epoch
        self.event('result_eligible' if ok else 'result_discarded_stale')
        return ok

    def transfer(self, reason):
        self.require_connected()
        if reason not in {'customer_request', 'verification_failed', 'unsupported_language', 'sensitive_action', 'capacity'}:
            raise ValueError('unrecognised transfer reason')
        self.invalidate('transfer_requested')
        self.phase = 'TRANSFER_PENDING'
        self.grant = None
        self.pending_transfer = f'{self.call_id}:{self.epoch}'
        # An authenticated transfer service would carry this via a separate channel.
        return {'transfer_id': self.pending_transfer, 'reason': reason,
                'language': self.language, 'requires_reverification': True}

    def acknowledge_transfer(self, transfer_id):
        if self.phase != 'TRANSFER_PENDING' or transfer_id != self.pending_transfer:
            self.event('transfer_receipt_rejected')
            return False
        self.phase = 'TRANSFERRED'
        self.connected = False
        self.event('transfer_acknowledged')
        return True
