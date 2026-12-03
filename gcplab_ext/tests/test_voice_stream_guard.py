import unittest, json, hmac
from gcplab_ext.voice.stream_guard import GuardedStream,evaluate_confirmations
from gcplab_ext.voice.gateway import Refused

class StreamGuardTests(unittest.TestCase):
 def setUp(self):
  self.s=GuardedStream(capacity=2); self.s.verify();self.e=self.s.begin();self.s.confirm('balance','a1','p1',self.e)
 def prepare(self):
  r=self.s.read('r','a1');self.s.render(r,lambda text: bytes(640*4));return r
 def test_no_confirmation(self):
  self.s.begin();self.assertRaises(Refused,self.s.read,'r','a1')
 def test_wrong_task(self):
  self.s.begin();self.assertRaises(Refused,self.s.confirm,'interest_rate','a1','p1',self.s.g.epoch);self.assertEqual(self.s.d.reads,0)
 def test_wrong_account(self):self.assertRaises(Refused,self.s.read,'r','a2')
 def test_wrong_principal(self):self.assertRaises(Refused,self.s.confirm,'balance','a1','p2',self.e)
 def test_stale_confirmation(self):self.assertRaises(Refused,self.s.confirm,'balance','a1','p1',self.e-1)
 def test_retry(self):self.assertEqual(self.s.read('r','a1'),self.s.read('r','a1'));self.assertEqual(self.s.d.reads,1)
 def test_capacity_and_retry(self):
  self.prepare();self.assertTrue(self.s.enqueue(self.e,0));self.assertTrue(self.s.enqueue(self.e,1));self.assertFalse(self.s.enqueue(self.e,2));self.assertEqual(len(self.s.queue),2);self.assertEqual(len(self.s.drain()),640);self.assertTrue(self.s.enqueue(self.e,2))
 def test_sequence(self):
  self.prepare();self.assertFalse(self.s.enqueue(self.e,1));self.assertTrue(self.s.enqueue(self.e,0));self.assertFalse(self.s.enqueue(self.e,0))
 def test_revoke_after_enqueue(self):
  self.prepare();self.s.enqueue(self.e,0);self.s.revoke();self.assertIsNone(self.s.drain());self.assertFalse(self.s.enqueue(self.e,1))
 def test_expiry_after_enqueue(self):
  self.prepare();self.s.enqueue(self.e,0);self.s.advance(500);self.assertIsNone(self.s.drain())
 def test_freshness_after_enqueue(self):
  self.prepare();self.s.enqueue(self.e,0);self.s.advance(101);self.assertIsNone(self.s.drain())
 def test_interrupt_after_enqueue(self):
  self.prepare();self.s.enqueue(self.e,0);self.s.interrupt();self.assertIsNone(self.s.drain());self.assertFalse(self.s.enqueue(self.e,1))
 def test_disconnect_after_enqueue(self):
  self.prepare();self.s.enqueue(self.e,0);self.s.disconnect();self.s.reconnect();self.assertIsNone(self.s.drain());self.assertRaises(Refused,self.s.read,'r','a1')
 def test_reverify_invalidates(self):
  self.prepare();self.s.enqueue(self.e,0);self.s.verify();self.assertIsNone(self.s.drain());self.assertRaises(Refused,self.s.read,'r','a1')
 def test_render_race(self):
  r=self.s.read('r','a1');
  def renderer(_):self.s.revoke();return bytes(640)
  self.assertRaises(Refused,self.s.render,r,renderer)
 def test_transfer(self):
  self.prepare();self.s.enqueue(self.e,0);p=self.s.transfer(b'fixture','desk',30);self.assertIsNone(self.s.drain());self.assertFalse(self.s.acknowledge(p,'0'*64));tag=hmac.new(b'fixture',json.dumps(p,sort_keys=True,separators=(',',':')).encode(),'sha256').hexdigest();self.assertTrue(self.s.acknowledge(p,tag));self.assertFalse(self.s.acknowledge(p,tag))
 def test_transfer_timeout(self):
  self.s.transfer(b'fixture','desk',30);self.s.advance(30);self.assertEqual(self.s.g.phase,'LISTENING');self.assertRaises(Refused,self.s.read,'r','a1')
 def test_transfer_disconnect(self):
  p=self.s.transfer(b'fixture','desk',30);self.s.disconnect();tag=hmac.new(b'fixture',json.dumps(p,sort_keys=True,separators=(',',':')).encode(),'sha256').hexdigest();self.assertFalse(self.s.acknowledge(p,tag))
 def test_revocation_preserves_disconnection(self):
  self.s.disconnect();self.s.revoke();self.s.reconnect();self.assertEqual(self.s.g.phase,'LISTENING');self.assertRaises(Refused,self.s.read,'r','a1')
 def test_revocation_preserves_transfer(self):
  p=self.s.transfer(b'fixture','desk',30);self.s.revoke();tag=hmac.new(b'fixture',json.dumps(p,sort_keys=True,separators=(',',':')).encode(),'sha256').hexdigest();self.assertTrue(self.s.acknowledge(p,tag))
 def test_invalid_transfer_deadline(self):
  self.assertRaises(ValueError,self.s.transfer,b'fixture','desk',0);self.assertEqual(self.s.g.phase,'SPEAKING')
 def test_confirm_fixture(self):
  r=evaluate_confirmations();self.assertEqual(r['historical']['wrong_task_reads'],1);self.assertEqual(r['correct'],12);self.assertEqual(r['wrong_task_reads'],0)
if __name__=='__main__':unittest.main()
