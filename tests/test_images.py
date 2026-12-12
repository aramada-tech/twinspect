"""Pictures compared (IMG-01: the server side; IMG-02 is the browser run)."""
import base64
import os
import struct
import zlib

from helpers import TmpCase
from twinspect import server


def png(path, w, h, pix):
    """A PNG of w x h, pix(x, y) -> (r, g, b)."""
    raw = b"".join(b"\x00" + b"".join(bytes(pix(x, y)) for x in range(w)) for y in range(h))
    chunk = lambda k, d: struct.pack(">I", len(d)) + k + d + struct.pack(">I", zlib.crc32(k + d) & 0xFFFFFFFF)  # noqa: E731
    data = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(data)
    return path


class TestImages(TmpCase):
    def test_img01_both_pictures_as_data_urls(self):
        a = png(os.path.join(self.L, "p.png"), 4, 3, lambda x, y: (255, 0, 0))
        b = png(os.path.join(self.R, "p.png"), 4, 3, lambda x, y: (255, 0, 0) if x else (0, 0, 255))
        app = server.App(self.L, self.R)
        d = app.r_image({"left": a, "right": b})
        self.assertEqual(d["left"]["type"], "image/png")
        self.assertTrue(d["left"]["url"].startswith("data:image/png;base64,"))
        with open(b, "rb") as f:
            self.assertEqual(base64.b64decode(d["right"]["url"].split(",", 1)[1]), f.read())
        fd = app.r_filediff({"left": a, "right": b})
        self.assertTrue(fd["left"]["binary"] and not fd["binary"]["same"])        # the page then shows Picture

    def test_img01_missing_side_too_big_and_not_a_picture(self):
        a = png(os.path.join(self.L, "p.png"), 2, 2, lambda x, y: (0, 0, 0))
        app = server.App(self.L, self.R)
        d = app.r_image({"left": a, "right": os.path.join(self.R, "p.png")})
        self.assertFalse(d["right"]["exists"])
        old = server.IMAGE_LIMIT
        server.IMAGE_LIMIT = 10
        try:
            self.assertTrue(app.r_image({"left": a, "right": ""})["left"]["too_big"])
        finally:
            server.IMAGE_LIMIT = old
        t = os.path.join(self.L, "x.txt")
        with open(t, "w") as f:
            f.write("x")
        with self.assertRaises(ValueError):
            app.r_image({"left": t, "right": t})
