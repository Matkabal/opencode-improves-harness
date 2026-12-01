import unittest
from benchmark.v11 import AUDIT, CORRECTED
class V11AuditTests(unittest.TestCase):
 def test_all_v1_challenges_audited(self): self.assertEqual(len(AUDIT),25)
 def test_c4_contract_removes_ambiguity(self): self.assertIn('must not change',CORRECTED['C4.1']['contract'])
 def test_c5_contract_defines_edges(self): self.assertIn('strictly greater',CORRECTED['C5.1']['contract'])
if __name__=='__main__': unittest.main()
