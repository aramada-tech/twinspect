"""Office documents compared as their text (DOC-01)."""
import io
import os
import zipfile
from contextlib import redirect_stdout

from helpers import TmpCase
from twinspect import cli, docs, server, textio
from twinspect import folders as F
from twinspect.rules import Rules

WNS = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'


def wp(text, style="", num=False):
    ppr = ""
    if style or num:
        ppr = "<w:pPr>" + (f'<w:pStyle w:val="{style}"/>' if style else "") + ("<w:numPr/>" if num else "") + "</w:pPr>"
    return f"<w:p>{ppr}<w:r><w:t>{text}</w:t></w:r></w:p>"


def docx(path, body, footer="", props=""):
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("[Content_Types].xml", "<Types/>")
        z.writestr("word/document.xml", f"<w:document {WNS}><w:body>{body}</w:body></w:document>")
        if footer:
            z.writestr("word/footer1.xml", f"<w:ftr {WNS}>{wp(footer)}</w:ftr>")
        z.writestr("docProps/core.xml", f"<core>{props}</core>")
    return path


def pptx(path, slides):
    ans = 'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"'
    with zipfile.ZipFile(path, "w") as z:
        for i, lines in enumerate(slides, 1):
            ps = "".join(f"<a:p><a:r><a:t>{t}</a:t></a:r></a:p>" for t in lines)
            z.writestr(f"ppt/slides/slide{i}.xml", f"<p:sld {ans} xmlns:p='x'><a:txBody>{ps}</a:txBody></p:sld>")
    return path


def odt(path, body):
    ns = ('xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0" '
          'xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0" '
          'xmlns:table="urn:oasis:names:tc:opendocument:xmlns:table:1.0"')
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("content.xml", f"<office:document-content {ns}><office:body><office:text>{body}"
                                  "</office:text></office:body></office:document-content>")
    return path


BODY = (wp("Brake control", "Heading1") + wp("The lamp SHALL light within 100 ms.") + wp("Item one", num=True)
        + '<w:tbl><w:tr><w:tc>' + wp("Signal") + '</w:tc><w:tc>' + wp("Value") + '</w:tc></w:tr></w:tbl>')


class TestDocuments(TmpCase):
    def test_doc01_word_text_headings_lists_tables_footer(self):
        p = docx(os.path.join(self.L, "spec.docx"), BODY, footer="Page footer")
        t = textio.read_text(p)
        self.assertEqual(t["document"], "Word")
        self.assertFalse(t["binary"])
        self.assertEqual(t["lines"][:4], ["# Brake control", "The lamp SHALL light within 100 ms.", "- Item one",
                                          "Signal | Value"])
        self.assertIn("--- footer1 ---", t["lines"])
        self.assertEqual(t["lines"][-1], "Page footer")

    def test_doc01_powerpoint_and_opendocument(self):
        t = textio.read_text(pptx(os.path.join(self.L, "deck.pptx"), [["Title"], ["Point A", "Point B"]]))
        self.assertEqual(t["lines"], ["--- Slide 1 ---", "Title", "--- Slide 2 ---", "Point A", "Point B"])
        body = ('<text:h text:outline-level="2">Scope</text:h><text:p>Plain <text:span>text</text:span></text:p>'
                '<text:list><text:list-item><text:p>One</text:p></text:list-item></text:list>')
        t = textio.read_text(odt(os.path.join(self.L, "note.odt"), body))
        self.assertEqual(t["lines"], ["## Scope", "Plain text", "- One"])

    def test_doc01_folder_compare_by_text_and_file_view_read_only(self):
        docx(os.path.join(self.L, "same.docx"), BODY, props="<a>author 1</a>")
        docx(os.path.join(self.R, "same.docx"), BODY, props="<a>author 2 saved later</a>")
        docx(os.path.join(self.L, "changed.docx"), BODY)
        docx(os.path.join(self.R, "changed.docx"), BODY.replace("100 ms", "200 ms"))
        res = F.compare(self.L, self.R, Rules())
        st = {(n.get("l") or n.get("r"))["rel"]: (n["status"], n.get("why", n.get("note", ""))) for n in F.walk(res["root"])
              if (n.get("l") or n.get("r")) and not (n.get("l") or n.get("r")).get("dir")}
        self.assertEqual(st["same.docx"][0], "minor")
        self.assertEqual(st["changed.docx"][0], "diff")
        app = server.App(self.L, self.R)
        out = app.r_filediff({"left": os.path.join(self.L, "changed.docx"), "right": os.path.join(self.R, "changed.docx")})
        self.assertTrue(out["left"]["readonly"] and out["left"]["document"] == "Word")
        self.assertEqual(len(out["diff"]["hunks"]), 1)
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = cli.main(["diff", os.path.join(self.L, "changed.docx"), os.path.join(self.R, "changed.docx")])
        self.assertEqual(code, 1)
        self.assertIn("+The lamp SHALL light within 200 ms.", buf.getvalue())

    def test_doc01_not_a_document_falls_back_to_bytes(self):
        p = os.path.join(self.L, "old.docx")
        with open(p, "wb") as f:
            f.write(b"\xd0\xcf\x11\xe0 old binary \x00\x01")
        t = textio.read_text(p)
        self.assertTrue(t["binary"])
        self.assertIn("old binary", t["document_error"])
        self.assertTrue(docs.is_document("x.PPTX") and not docs.is_document("x.xlsx"))
