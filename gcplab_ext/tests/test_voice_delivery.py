import unittest, hmac, json
from gcplab_ext.voice.delivery import Delivery, Transfer, Evidence, retrieve, Sandbox, pcm_frames, cosine
from gcplab_ext.voice.gateway import Refused
class DeliveryTests(unittest.TestCase):
 def setUp(self):
  self.g=Delivery();self.g.grant('c','p','a','balance',200)
 def read(self,key='r',purpose='balance'):return self.g.read(key,'c','p','a',purpose,self.g.turn)
 def test_retry(self):
  r=self.read();self.assertEqual(self.read(),r);self.assertEqual(self.g.reads,1)
 def test_new_read(self):
  r=self.read();self.g.advance(20);self.assertGreater(self.read('r2').as_of,r.as_of);self.assertEqual(self.g.reads,2)
 def test_expiry(self):
  r=self.read();self.g.advance(200);self.assertFalse(self.g.deliverable(r));self.assertRaises(Refused,self.g.render,r)
 def test_revocation(self):
  r=self.read();self.g.revoke();self.assertFalse(self.g.deliverable(r))
 def test_freshness(self):
  r=self.read();self.g.advance(101);self.assertFalse(self.g.deliverable(r));self.assertRaises(Refused,self.read)
 def test_turn(self):
  r=self.read();self.g.new_turn();self.assertFalse(self.g.deliverable(r));self.assertRaises(Refused,self.read)
 def test_regrant(self):
  r=self.read();self.g.grant('c','p','a','balance',200);self.assertFalse(self.g.deliverable(r));self.assertRaises(Refused,self.read)
 def test_purpose(self):self.assertRaises(Refused,self.read,'r','interest_rate')
 def test_wrong_account(self):self.assertRaises(Refused,self.g.read,'r','c','p','b','balance',0)
 def test_render(self):self.assertEqual(self.g.render(self.read()),'GBP 123.45')
class TransferTests(unittest.TestCase):
 def setUp(self):self.t=Transfer(b'local-fixture-only','c','desk','n1',50)
 def tag(self,p):return hmac.new(b'local-fixture-only',json.dumps(p,sort_keys=True,separators=(',',':')).encode(),'sha256').hexdigest()
 def test_good(self):
  p=self.t.payload();self.assertTrue(self.t.acknowledge(p,self.tag(p),49));self.assertFalse(self.t.acknowledge(p,self.tag(p),49))
 def test_bad_signature(self):self.assertFalse(self.t.acknowledge(self.t.payload(),'0'*64,1));self.assertEqual(self.t.state,'PENDING')
 def test_wrong_receiver(self):
  p=self.t.payload();p['receiver']='other';self.assertFalse(self.t.acknowledge(p,self.tag(p),1))
 def test_late(self):
  p=self.t.payload();self.assertFalse(self.t.acknowledge(p,self.tag(p),50));self.assertEqual(self.t.state,'FALLBACK')
 def test_timeout(self):self.assertEqual(self.t.tick(50),'FALLBACK')
class EvidenceTests(unittest.TestCase):
 def test_filtered(self):
  def e(id,tenant='a',rev=1,expiry=20,model='fixture-v1',vec=(1.,0.)):return Evidence(id,'image',vec,tenant,rev,expiry,'region:1','fixture',model)
  items=[e('foreign','b'),e('stale',rev=0),e('expired',expiry=5),e('wrong-model',model='v2'),e('ok',vec=(.8,.2)),e('second',vec=(.2,.8))]
  self.assertEqual([x.id for x in retrieve((1.,0.),items,'a',1,5)],['ok','second'])
 def test_zero(self):self.assertRaises(ValueError,cosine,(0.,0.),(1.,0.))
 def test_mismatch(self):self.assertRaises(ValueError,cosine,(1.,),(1.,0.))
class ScreenTests(unittest.TestCase):
 def test_allowed(self):self.assertTrue(Sandbox().act(1,'halcyon.invalid','open_statement','statement')['statement_open'])
 def test_foreign(self):self.assertRaises(Refused,Sandbox().act,1,'else.invalid','open_statement','statement')
 def test_write(self):self.assertRaises(Refused,Sandbox().act,1,'halcyon.invalid','submit_payment','statement')
 def test_stale(self):
  s=Sandbox();s.act(1,'halcyon.invalid','open_statement','statement');self.assertRaises(Refused,s.act,1,'halcyon.invalid','open_statement','statement')
class MediaTests(unittest.TestCase):
 def test_frames(self):
  raw=bytes(1282);f,r=pcm_frames(raw);self.assertEqual([len(x) for x in f],[640,640]);self.assertEqual(len(r),2)
 def test_odd(self):self.assertRaises(ValueError,pcm_frames,b'x')
 def test_output(self):self.assertEqual(len(pcm_frames(bytes(960),24000)[0][0]),960)
