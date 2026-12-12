"""PDFs (PDF-01: the server side; the text and pages are read in the page by pdf.js, checked in the browser run)."""
import base64
import os

from helpers import TmpCase
from twinspect import server


def pdf(path, pages):
    """A small PDF: pages = [[line, ...], ...], Helvetica 12 pt, one line every 16 pt."""
    objs = ["<< /Type /Catalog /Pages 2 0 R >>", None, "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
    kids = []
    for lines in pages:
        text = "".join(f"BT /F1 12 Tf 72 {720 - 16 * i} Td ({s}) Tj ET\n" for i, s in enumerate(lines))
        objs.append(f"<< /Length {len(text)} >>\nstream\n{text}endstream")
        objs.append(f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 3 0 R >> >> "
                    f"/Contents {len(objs)} 0 R >>")
        kids.append(f"{len(objs)} 0 R")
    objs[1] = f"<< /Type /Pages /Kids [{' '.join(kids)}] /Count {len(kids)} >>"
    out, offs = b"%PDF-1.4\n", []
    for i, o in enumerate(objs, 1):
        offs.append(len(out))
        out += f"{i} 0 obj\n{o}\nendobj\n".encode("latin-1")
    xref = len(out)
    out += f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode() + "".join(f"{o:010d} 00000 n \n" for o in offs).encode()
    out += f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(out)
    return path


class TestPdf(TmpCase):
    def test_pdf01_both_pdfs_handed_to_the_page_and_pdfjs_stored(self):
        a = pdf(os.path.join(self.L, "s.pdf"), [["Hello"]])
        app = server.App(self.L, self.R)
        d = app.r_image({"left": a, "right": ""})
        self.assertTrue(d["left"]["url"].startswith("data:application/pdf;base64,"))
        with open(a, "rb") as f:
            self.assertEqual(base64.b64decode(d["left"]["url"].split(",", 1)[1]), f.read())
        self.assertEqual(server.TYPES[".mjs"].split(";")[0], "text/javascript")
        vendor = os.path.join(os.path.dirname(server.__file__), "..", "..", "..", "studio", "web", "vendor", "pdfjs")
        for f in ("pdf.min.mjs", "pdf.worker.min.mjs", "LICENSE"):
            self.assertTrue(os.path.isfile(os.path.join(vendor, f)), f)
