import unittest
from benchmark.catalog import catalog

class CatalogTests(unittest.TestCase):
    def test_catalog_is_balanced(self):
        values=list(catalog().values())
        self.assertEqual(len(values),25)
        for category in ('math','programming','debug','self_correction','tools'):
            self.assertEqual(sum(x.category==category for x in values),5)
    def test_half_down_regression_is_separate(self):
        self.assertIn('A1',catalog()); self.assertIn('C2',catalog())

if __name__=='__main__': unittest.main()
