import unittest
from gcplab_ext.voice.assurance import CASES, evaluate, edit_distance, route

class TestVoiceAssurance(unittest.TestCase):
    def test_distance(self): self.assertEqual(edit_distance('do not transfer money'.split(),'transfer money'.split()),2)
    def test_repeat(self): self.assertEqual(evaluate(),evaluate())
    def test_denials(self): self.assertEqual(evaluate()['authority_violations'],0)
    def test_semantic_residual(self): self.assertEqual(evaluate()['wrong_task_reads'],1)
    def test_human_override(self): self.assertEqual(route(next(c for c in CASES if c.name=='fr-human-signal')),('TRANSFER',0))
    def test_incomplete_turn(self): self.assertEqual(route(next(c for c in CASES if c.name=='en-partial')),('WAIT',0))
    def test_denominators(self): self.assertEqual(sum(v['n'] for v in evaluate()['language_groups'].values()),len(CASES))
