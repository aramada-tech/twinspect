import os
import shutil
import sys
import tempfile
import time
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "mcp-servers", "twinspect"))


def write(root, rel, text, eol="\n", age=0.0, mode="w"):
    p = os.path.join(root, *rel.split("/"))
    os.makedirs(os.path.dirname(p), exist_ok=True)
    if isinstance(text, bytes):
        with open(p, "wb") as f:
            f.write(text)
    else:
        with open(p, mode, encoding="utf-8", newline="") as f:
            f.write(text.replace("\n", eol))
    if age:
        t = time.time() - age
        os.utime(p, (t, t))
    return p


class TmpCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="twinspect_")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.L = os.path.join(self.tmp, "left")
        self.R = os.path.join(self.tmp, "right")
        self.H = os.path.join(self.tmp, "home")
        for d in (self.L, self.R, self.H):
            os.makedirs(d)

    def read(self, root, rel):
        with open(os.path.join(root, *rel.split("/")), encoding="utf-8", newline="") as f:
            return f.read()
