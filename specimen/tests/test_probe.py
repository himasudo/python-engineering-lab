import unittest
from trace_probe import accepts, message

class ProbeTests(unittest.TestCase):
    def test_bounds(self):
        self.assertTrue(accepts('3.12', '>=3.10,<4'))
        self.assertFalse(accepts('4.0', '>=3.10,<4'))

    def test_packaged_resource(self):
        self.assertIn('installed artifact', message())

if __name__ == '__main__': unittest.main()
