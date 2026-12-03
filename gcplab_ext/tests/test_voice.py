import unittest
from gcplab_ext.voice.gateway import Gateway, Chunk, Refused
from gcplab_ext.voice.run_lab import run

class VoiceTests(unittest.TestCase):
    def setUp(self):self.g=Gateway('call-1')
    def test_no_recording_without_consent(self): self.assertEqual(self.g.record(4),0)
    def test_consent_revoked(self):
        self.g.set_consent(True);self.assertEqual(self.g.record(4),4)
        self.g.set_consent(False);self.assertEqual(self.g.record(4),0)
    def test_frame_fence(self):
        e=self.g.begin_response();self.assertTrue(self.g.enqueue(Chunk(e,0)))
        self.g.interrupt();self.assertIsNone(self.g.play());self.assertFalse(self.g.enqueue(Chunk(e,1)))
    def test_new_epoch(self):
        e=self.g.begin_response();n=self.g.begin_response();self.assertNotEqual(e,n)
        self.assertTrue(self.g.enqueue(Chunk(n,0)));self.assertEqual(self.g.play().generation,n)
    def test_bounded_buffer(self):
        e=self.g.begin_response();self.assertTrue(all(self.g.enqueue(Chunk(e,i)) for i in range(5)))
        self.assertFalse(self.g.enqueue(Chunk(e,5)));self.assertEqual(len(self.g.buffer),5)
    def test_duplicate_sequence(self):
        e=self.g.begin_response();self.assertTrue(self.g.enqueue(Chunk(e,1)));self.assertFalse(self.g.enqueue(Chunk(e,1)))
    def test_preverification_refusal(self):
        with self.assertRaises(Refused):self.g.read_balance('r','p','a',self.g.epoch)
    def test_wrong_account(self):
        self.g.verify_fixture('p','a',True)
        with self.assertRaises(Refused):self.g.read_balance('r','p','other',self.g.epoch)
    def test_wrong_principal(self):
        self.g.verify_fixture('p','a',True)
        with self.assertRaises(Refused):self.g.read_balance('r','other','a',self.g.epoch)
    def test_write_denied(self):
        self.g.verify_fixture('p','a',True)
        with self.assertRaises(Refused):self.g.read_balance('r','p','a',self.g.epoch,tool='payment:write')
    def test_expiry(self):
        self.g.verify_fixture('p','a',True,10);self.g.advance(10)
        with self.assertRaises(Refused):self.g.read_balance('r','p','a',self.g.epoch)
    def test_read_replay(self):
        self.g.verify_fixture('p','a',True)
        self.assertEqual(self.g.read_balance('r','p','a',self.g.epoch),self.g.read_balance('r','p','a',self.g.epoch));self.assertEqual(self.g.backend_reads,1)
    def test_key_conflict(self):
        self.g.verify_fixture('p','a',True);self.g.read_balance('r','p','a',self.g.epoch)
        self.g.verify_fixture('p','b',True)
        with self.assertRaises(Refused):self.g.read_balance('r','p','b',self.g.epoch)
    def test_cancelled_result(self):
        e=self.g.begin_response();self.g.interrupt();self.assertFalse(self.g.accept_tool_result(e))
    def test_reconnect(self):
        self.g.verify_fixture('p','a',True);self.g.set_consent(True);self.g.disconnect();self.g.reconnect()
        self.assertIsNone(self.g.grant);self.assertFalse(self.g.consent)
    def test_transfer(self):
        self.g.verify_fixture('p','a',True);h=self.g.transfer('customer_request');self.assertTrue(h['requires_reverification']);self.assertIsNone(self.g.grant)
        self.assertFalse(self.g.acknowledge_transfer('wrong'));self.assertTrue(self.g.acknowledge_transfer(h['transfer_id']))
        with self.assertRaises(Refused):self.g.begin_response()
    def test_language(self):
        self.assertTrue(self.g.set_language('hi-IN'));self.assertFalse(self.g.set_language('xx'));self.assertEqual(self.g.language,'hi-IN')
    def test_reproducible_scenarios(self):
        self.assertEqual(run(),run());self.assertEqual(run()['totals']['fenced_stale_ms_played'],0)
        self.assertEqual(run()['totals']['late_chunks_rejected'],9)

if __name__=='__main__':unittest.main()
