"""Deterministic scenarios; output counts and logical times, not model measurements."""
import json
from .gateway import Gateway, Chunk, Refused


def run():
    rows=[]
    for queued in (1, 3, 5):
        for late in (0, 1, 2):
            g=Gateway(f'case-{queued}-{late}')
            e=g.begin_response()
            for i in range(queued):
                assert g.enqueue(Chunk(e,i))
            g.advance(100)
            g.interrupt()
            for i in range(late):
                assert not g.enqueue(Chunk(e,queued+i))
            new=g.begin_response()
            assert g.enqueue(Chunk(new,0))
            assert g.play().generation==new
            rows.append({'queued':queued,'late':late,'unfenced_stale_ms_assumption':20*(queued+late),
                         'fenced_stale_ms_played':g.played_ms-20,
                         'fenced_queued_ms_discarded':g.discarded_ms,
                         'late_chunks_rejected':g.stale_attempts})
    g=Gateway('call-fixture'); counts={}
    e=g.begin_response()
    try:g.read_balance('r1','p1','a1',e)
    except Refused:counts['preauth_refused']=True
    g.set_consent(False);counts['frames_before_consent']=g.record(5)
    g.verify_fixture('p1','a1',True)
    a=g.read_balance('r1','p1','a1',e);b=g.read_balance('r1','p1','a1',e)
    counts['duplicate_same_result']=a==b
    counts['backend_reads']=g.backend_reads
    g.interrupt();counts['old_result_eligible']=g.accept_tool_result(e)
    g.disconnect();g.reconnect();counts['grant_after_reconnect']=g.grant is not None
    counts['recording_after_reconnect']=g.consent
    assert g.set_language('hi-IN');h=g.transfer('customer_request')
    counts['transfer_wrong_ack_accepted']=g.acknowledge_transfer('wrong')
    counts['transfer_correct_ack_accepted']=g.acknowledge_transfer(h['transfer_id'])
    counts['raw_media_logged']=any('audio' in x or 'transcript' in x for x in g.ledger)
    return {'execution':'EXECUTED-SIMULATION','clock':'logical milliseconds; not measured cloud latency',
            'speech_or_model_invoked':False,'scenarios':rows,'totals':{k:sum(r[k] for r in rows) for k in ('unfenced_stale_ms_assumption','fenced_stale_ms_played','fenced_queued_ms_discarded','late_chunks_rejected')},
            'control_scenario':counts}
if __name__=='__main__':print(json.dumps(run(),indent=2,sort_keys=True))
