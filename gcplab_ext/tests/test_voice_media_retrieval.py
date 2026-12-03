import unittest
from gcplab_ext.voice.media_retrieval import run,wave_bytes,audio_vector,spectrogram_png,image_vector,text_vector
from gcplab_ext.voice.delivery import cosine
class MediaRetrievalTests(unittest.TestCase):
 def test_held_out(self):
  r=run();self.assertEqual(r['correct'],r['n']);self.assertFalse(r['foreign_returned'])
 def test_vector_alignment(self):self.assertGreater(cosine(audio_vector(wave_bytes(800)),image_vector(spectrogram_png(wave_bytes(800)))),.999)
 def test_unknown_text(self):self.assertRaises(ValueError,text_vector,900)
 def test_silence(self):self.assertRaises(ValueError,audio_vector,wave_bytes(400,amp=0))
if __name__=='__main__':unittest.main()
