"""Run the verified companion scripts on small local fixtures, never on user files.

Use skill-python after a fresh install. Check the printed paths first if a previous
copy of one of these three skills is in use. No API requests or model downloads.
"""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from PIL import Image
from pptx import Presentation
from docx import Document
from openpyxl import Workbook, load_workbook
from pypdf import PdfReader
from reportlab.pdfgen.canvas import Canvas

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills/video-director/scripts"))
import skill_inventory


def main():
    base = Path(os.environ["VIDEO_DIRECTOR_HOME"])
    report, known = skill_inventory.current(base)
    print("Skill directory", report["destination"])

    with tempfile.TemporaryDirectory(dir=base) as tmp:
        folder = Path(tmp)

        def run(skill, script, *args):
            path = known[skill] / "scripts" / script
            print("Running", path, flush=True)
            return subprocess.check_output(
                [sys.executable, "-B", "-X", "utf8", str(path), *map(str, args)],
                cwd=folder,
                encoding="utf-8",
                timeout=90,
            )

        result = run(
            "ui-ux-pro-max", "search.py", "Apple native experience", "--domain", "style", "-n", "1"
        )
        assert "apple-native-experience" in result
        deck = Presentation()
        slide = deck.slides.add_slide(deck.slide_layouts[0])
        slide.shapes.title.text = "产品分镜"
        deck.save(folder / "source.pptx")
        run("frontend-slides", "extract-pptx.py", "source.pptx", "slides")
        slides = json.loads((folder / "slides/extracted-slides.json").read_bytes())
        assert slides[0]["title"] == "产品分镜"
        doc = Document()
        doc.add_paragraph("字幕")
        doc.save(folder / "source.docx")
        assert Document(folder / "source.docx").paragraphs[0].text == "字幕"
        book = Workbook()
        book.active["A1"] = 24
        book.save(folder / "source.xlsx")
        assert load_workbook(folder / "source.xlsx").active["A1"].value == 24
        page = Canvas(str(folder / "page.pdf"))
        page.drawString(72, 390, "Shot 1")
        page.save()
        assert "Shot 1" in PdfReader(folder / "page.pdf").pages[0].extract_text()
        (folder / "source.html").write_text(
            '<!DOCTYPE html><html lang="en"><meta charset="utf-8"><title>Cut</title>'
            '<body style="margin:0"><svg xmlns="http://www.w3.org/2000/svg" role="img" '
            'aria-label="Two shots in sequence" viewBox="0 0 320 120">'
            '<rect x="8" y="20" width="116" height="80" rx="10" fill="#0066cc"/>'
            '<path d="M130 60H180m-12 -12 12 12 -12 12" fill="none" stroke="#1d1d1f" stroke-width="5"/>'
            '<rect x="192" y="20" width="116" height="80" rx="10" fill="#334155"/></svg></body></html>',
            encoding="utf-8",
        )
        run("diagram-design", "export_png.py", "source.html", "result.png", "1")
        with Image.open(folder / "result.png") as im:
            assert im.size == (320, 120) and im.getpixel((40, 40))[:3] == (0, 102, 204)
    print("PASS local UI/UX lookup, slides extraction, DOCX, XLSX, PDF and diagram export")


if __name__ == "__main__":
    main()
