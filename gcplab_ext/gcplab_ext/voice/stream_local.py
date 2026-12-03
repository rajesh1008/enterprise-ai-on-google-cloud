"""V8: local PCM buffers and keyboard UI fixture. No audio device or external site."""
import hashlib,json,subprocess,tempfile,wave
from pathlib import Path
from .stream_guard import GuardedStream,evaluate_confirmations
from .media_retrieval import run as retrieval_run

def synthesise(text):
    with tempfile.TemporaryDirectory() as td:
        src=Path(td)/'source.wav';dst=Path(td)/'pcm.wav'
        subprocess.run(['espeak','-v','en-gb','-w',str(src),text],check=True,capture_output=True)
        subprocess.run(['ffmpeg','-nostdin','-loglevel','error','-y','-i',str(src),'-ac','1','-ar','16000','-c:a','pcm_s16le',str(dst)],check=True,capture_output=True)
        with wave.open(str(dst),'rb') as w:raw=w.readframes(w.getnframes())
    return raw+bytes((-len(raw))%640)

def stream():
    s=GuardedStream(capacity=3);s.verify(ttl=1000);e=s.begin();s.confirm('balance','a1','p1',e);r=s.read('r','a1');s.render(r,synthesise)
    assert len(s.frames)>4
    total=len(s.frames);hash_all=hashlib.sha256(b''.join(s.frames)).hexdigest()
    for i in range(3):assert s.enqueue(e,i)
    assert not s.enqueue(e,3);first=s.drain();assert len(first)==640;assert s.enqueue(e,3)
    assert len(s.queue)==3;s.interrupt();assert s.drain() is None;assert not s.enqueue(e,4)
    assert len(s.sent)==1
    # Fresh output generation: payload is rendered anew from the separately confirmed current receipt.
    e2=s.begin();s.confirm('balance','a1','p1',e2);r2=s.read('r2','a1');s.render(r2,synthesise);assert s.enqueue(e2,0)
    s.revoke();assert s.drain() is None;assert not s.enqueue(e2,1)
    return dict(execution='EXECUTED-LOCAL',source_frames=total,source_pcm_sha256=hash_all,frames_handed_to_memory_sink=1,
       sink_sha256=hashlib.sha256(first).hexdigest(),max_queue_frames=3,backpressure=True,interrupt_discarded_frames=3,
       old_callback_rejected=True,revocation_blocks_new_generation=True,backend_reads=s.d.reads,
       limitation='Actual synthetic PCM bytes, logical event ordering, in-memory sink; no acoustic barge-in, concurrent device playback or audible latency.')

def keyboard(fixture):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b=p.chromium.launch(executable_path='/usr/bin/chromium',headless=True,args=['--no-sandbox']);page=b.new_page();page.route('**/*',lambda r:r.abort())
        page.set_content(Path(fixture).read_text());page.keyboard.press('Tab');assert page.locator(':focus').get_attribute('id')=='open_statement';page.keyboard.press('Enter')
        assert page.get_by_role('status').inner_text()=='Synthetic statement open';assert page.evaluate('window.revision()')==2
        result=dict(execution='EXECUTED-LOCAL',keyboard_focus=True,keyboard_activation=True,status_role=True,aria_live=page.get_by_role('status').get_attribute('aria-live'),browser_version=b.version,
          limitation='Keyboard and DOM semantics only; no assistive-technology user testing, screen reader announcement measurement or WCAG conformance claim.')
        b.close();return result

if __name__=='__main__':
    print(json.dumps(dict(stream=stream(),retrieval=retrieval_run('fixtures/voice/bands'),keyboard=keyboard('fixtures/voice/statement.html'),confirmations=evaluate_confirmations()),indent=2,ensure_ascii=False))
