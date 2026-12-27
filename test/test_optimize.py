import os
import shutil
import tempfile
import unittest

from ciel.common import Version
from ciel.manage import optimize

CHUNK = 1 << 16


class OptimizeTest(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.root)
        self.version = Version(name="abc", pdk="sky130")
        self.vdir = str(self.version.get_dir(self.root))

    def write(self, rel, data):
        path = os.path.join(self.vdir, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as f:
            f.write(data)
        return path

    def read(self, path):
        with open(path, "rb") as f:
            return f.read()

    def test_same_prefix_different_tail_not_linked(self):
        prefix = b"x" * CHUNK
        a = self.write("sky130A/a.gds", prefix + b"one")
        b = self.write("sky130A/b.gds", prefix + b"two")
        self.assertEqual(optimize(self.root, self.version), 0)
        self.assertFalse(os.path.islink(a))
        self.assertFalse(os.path.islink(b))
        self.assertEqual(self.read(a), prefix + b"one")
        self.assertEqual(self.read(b), prefix + b"two")

    def test_large_duplicates_linked(self):
        data = b"y" * (3 * CHUNK + 5)
        a = self.write("sky130A/d1/a.gds", data)
        b = self.write("sky130A/d2/b.gds", data)
        self.assertEqual(optimize(self.root, self.version), len(data))
        self.assertEqual(os.path.islink(a) + os.path.islink(b), 1)
        self.assertEqual(self.read(a), data)
        self.assertEqual(self.read(b), data)

    def test_duplicates_across_variants(self):
        data = b"z" * (CHUNK + 10)
        a = self.write("sky130A/libs/a.lef", data)
        b = self.write("sky130B/libs/a.lef", data)
        c = self.write("sky130B/libs/c.lef", data[:-1] + b"!")
        self.assertEqual(optimize(self.root, self.version), len(data))
        self.assertEqual(os.path.islink(a) + os.path.islink(b), 1)
        self.assertFalse(os.path.islink(c))
        self.assertEqual(self.read(a), data)
        self.assertEqual(self.read(b), data)
        self.assertEqual(self.read(c), data[:-1] + b"!")

    def test_recovered_bytes_sum(self):
        big = b"b" * (CHUNK + 1)
        small = b"s" * 10
        self.write("sky130A/1", big)
        self.write("sky130A/2", big)
        self.write("sky130B/3", big)
        self.write("sky130A/4", small)
        self.write("sky130B/5", small)
        self.write("sky130B/6", b"unique")
        self.assertEqual(optimize(self.root, self.version), 2 * len(big) + len(small))


if __name__ == "__main__":
    unittest.main()
