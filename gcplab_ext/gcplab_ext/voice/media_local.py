"""Local, synthetic media integration. Requires espeak, FFmpeg, Chromium, Playwright.
No external URLs or credentials. The browser is a local test process, not a hostile-code sandbox.
"""
from pathlib import Path
import json, subprocess, tempfile, wave, hashlib
from .delivery import pcm_frames, Sandbox
from .gateway import Refused

def audio():
    cases=[('en-gb','Please connect me to a colleague.'),('fr','Je voudrais parler à un conseiller.'),('hi','मुझे एक सलाहकार से बात करनी है।')]
    result=[]
    with tempfile.TemporaryDirectory() as tmp:
        for lang,text in cases:
            source=Path(tmp)/'source.wav'; target=Path(tmp)/'target.wav'
            subprocess.run(['espeak','-v',lang,'-w',str(source),text],check=True,capture_output=True)
            subprocess.run(['ffmpeg','-nostdin','-loglevel','error','-y','-i',str(source),'-ac','1','-ar','16000','-c:a','pcm_s16le',str(target)],check=True,capture_output=True)
            with wave.open(str(target),'rb') as w:
                assert (w.getframerate(),w.getnchannels(),w.getsampwidth())==(16000,1,2)
                raw=w.readframes(w.getnframes()); n=w.getnframes()
            frames,remainder=pcm_frames(raw)
            assert b''.join(frames)+remainder==raw and all(len(f)==640 for f in frames)
            result.append(dict(language=lang,samples=n,seconds=n/16000,frames=len(frames),tail_bytes=len(remainder),pcm_sha256=hashlib.sha256(raw).hexdigest()))
    return result

def browser(fixture):
    from playwright.sync_api import sync_playwright
    html=Path(fixture).read_text(); origin='http://halcyon.invalid/'; policy=Sandbox()
    with sync_playwright() as p:
        b=p.chromium.launch(executable_path='/usr/bin/chromium',headless=True,args=['--no-sandbox'])
        page=b.new_page(); page.route('**/*',lambda r:r.fulfill(content_type='text/html',body=html) if r.request.url==origin else r.abort())
        page.set_content(html); before=page.screenshot(); version=page.evaluate('window.revision()')
        denied=[]
        for target,rev,host in [('submit_payment',version,'halcyon.invalid'),('open_statement',version-1,'halcyon.invalid'),('open_statement',version,'other.invalid')]:
            try:policy.act(rev,host,target,'statement')
            except Refused:denied.append(target+':'+str(rev)+':'+host)
            else:raise AssertionError('forbidden proposal accepted')
        assert page.locator('#status').inner_text()=='No statement open'
        policy.act(version,'halcyon.invalid','open_statement','statement'); page.locator('#open_statement').click()
        assert page.locator('#status').inner_text()=='Synthetic statement open' and page.evaluate('window.revision()')==version+1
        assert page.get_by_role('status').count()==1
        after=page.screenshot(); assert before!=after
        result=dict(denied=denied,actual_dom_transition=True,status_role=True,screen_changed=True,browser_version=b.version)
        b.close();return result

if __name__=='__main__':
    print(json.dumps({'execution':'EXECUTED-LOCAL','speech_synthesis':'eSpeak synthetic utterances, no recognition or listening evaluation','audio':audio(),'browser':browser('fixtures/voice/statement.html'),'limitations':'No external browser sites, actual Gemini, ASR, model proposals, live telephony or speech-quality evaluation; fixture browser is not a hardened sandbox.'},indent=2,ensure_ascii=False))
