from google.genai import types

async def send_frame(session, frame):
    if len(frame) != 640:
        raise ValueError('expected 20 ms PCM16 at 16 kHz')
    blob = types.Blob(data=frame, mime_type='audio/pcm;rate=16000')
    await session.send_realtime_input(audio=blob)
