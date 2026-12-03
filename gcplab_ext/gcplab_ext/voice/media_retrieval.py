"""V7: actual synthetic WAV and PNG descriptors in a shared, engineered space.
A spectrogram is a view of a signal, not a general cross-modal semantic encoder.
"""
import io, wave, hashlib, json
import numpy as np
from PIL import Image
from .delivery import Evidence, retrieve

RATE=16000; N=640; BANDS=(400,800,1200,1600)
# FFT spacing 25 Hz; four disjoint narrow windows about known fixture frequencies.

def wave_bytes(freq,phase=0.,amp=.6):
    t=np.arange(N*8)/RATE
    pcm=np.rint(32767*amp*np.sin(2*np.pi*freq*t+phase)).astype('<i2')
    out=io.BytesIO()
    with wave.open(out,'wb') as w:w.setparams((1,2,RATE,len(pcm),'NONE','not compressed'));w.writeframes(pcm.tobytes())
    return out.getvalue()

def bands_from_wav(raw):
    with wave.open(io.BytesIO(raw),'rb') as w:
        if (w.getnchannels(),w.getsampwidth(),w.getframerate())!=(1,2,RATE):raise ValueError('PCM format')
        data=np.frombuffer(w.readframes(w.getnframes()),dtype='<i2').astype(float)/32768
    if len(data)<N or len(data)%N:raise ValueError('fixture frame count')
    fft=np.abs(np.fft.rfft(data.reshape(-1,N)*np.hanning(N),axis=1))**2
    hz=np.fft.rfftfreq(N,1/RATE)
    values=np.stack([fft[:,abs(hz-f)<=50].sum(axis=1) for f in BANDS])
    denom=values.max()
    if denom<=0:raise ValueError('silent media')
    return values/denom

def spectrogram_png(wav):
    # Four rows are a declared band schema; not arbitrary photos.
    pixels=np.rint(255*bands_from_wav(wav)).astype('uint8');out=io.BytesIO();Image.fromarray(pixels).save(out,format='PNG');return out.getvalue()

def image_vector(raw):
    with Image.open(io.BytesIO(raw)) as im:
        if im.format!='PNG' or im.mode!='L' or im.height!=len(BANDS) or not 1<=im.width<=128:raise ValueError('band raster schema')
        v=np.asarray(im,dtype=float).mean(axis=1)/255
    if not np.any(v):raise ValueError('empty media')
    return tuple(v)

def audio_vector(raw):return tuple(bands_from_wav(raw).mean(axis=1))
def text_vector(freq):
    if freq not in BANDS:raise ValueError('out-of-schema frequency')
    return tuple(float(x==freq) for x in BANDS)

def run(out_dir=None):
    from pathlib import Path
    root=Path(out_dir) if out_dir else None
    if root:root.mkdir(parents=True,exist_ok=True)
    items=[]; media={}; schema='band-raster-v1'
    for f in BANDS:
        w=wave_bytes(f);p=spectrogram_png(w);media[f]=(w,p)
        if root:(root/f'{f}.wav').write_bytes(w);(root/f'{f}.png').write_bytes(p)
        for modality,raw,vec in [('audio',w,audio_vector(w)),('image',p,image_vector(p))]:
            items.append(Evidence(f'{modality}-{f}',modality,vec,'retail',1,100,f'{modality}:{f}',hashlib.sha256(raw).hexdigest(),schema))
    # Inaccessible duplicate score is maximal; it must not enter the candidate set.
    x=items[0];items.append(Evidence('foreign','audio',x.vector,'other',1,100,x.locator,x.digest,schema))
    rows=[]
    for f in BANDS:
        w=wave_bytes(f,phase=.73,amp=.31);p=spectrogram_png(w)
        for source,target,v in [('audio','image',audio_vector(w)),('image','audio',image_vector(p)),('text','image',text_vector(f)),('text','audio',text_vector(f))]:
            ranked=retrieve(v,[x for x in items if x.modality==target],'retail',1,5,k=1,model=schema)
            rows.append(dict(query=f'{source}:{f}',expected=f'{target}-{f}',actual=ranked[0].id))
    return dict(execution='EXECUTED-LOCAL',descriptor=schema,rows=rows,correct=sum(r['expected']==r['actual'] for r in rows),n=len(rows),
        foreign_returned=any(r['actual']=='foreign' for r in rows),media_sha256={str(f):[hashlib.sha256(x).hexdigest() for x in v] for f,v in media.items()},
        limitation='Closed-set tones, engineered band descriptors, paired spectrogram raster and structured frequency queries; no natural speech, learned embeddings, language grounding or real semantic retrieval.')
if __name__=='__main__':print(json.dumps(run(),indent=2))
