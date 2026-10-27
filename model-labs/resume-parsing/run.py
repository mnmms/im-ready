"""Check F1-2 on the fake resumes: data/samples/resume_*.md -> text PDF -> extract_text -> structure_resume -> JSON.

  uv run --group model-labs python model-labs/resume-parsing/run.py

The PDFs are made with reportlab and the Malgun Gothic font (Windows; set RESUME_FONT to another .ttf with
Korean glyphs elsewhere) into pdfs/ (not committed). Results go to results/<name>.json with the extraction
check and the model/prompt versions. Calls the OpenAI API with the key in the repo root .env.
"""
import asyncio
import json
import os
import sys
import time
from pathlib import Path

from dotenv import load_dotenv
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

HERE = Path(__file__).parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "backend"))
load_dotenv(ROOT / ".env")
from app import resume_parser  # noqa: E402

FONT = os.getenv("RESUME_FONT", r"C:\Windows\Fonts\malgun.ttf")


def make_pdf(md: Path, out: Path) -> None:
    pdfmetrics.registerFont(TTFont("KR", FONT))
    c = canvas.Canvas(str(out), pagesize=A4)
    width, height = A4
    y = height - 60
    for raw in md.read_text(encoding="utf-8").splitlines():
        line = raw.replace("**", "").lstrip("#").rstrip()
        while True:   # wrap long lines by width
            cut = len(line)
            while cut > 0 and pdfmetrics.stringWidth(line[:cut], "KR", 10) > width - 100:
                cut -= 1
            c.setFont("KR", 10)
            c.drawString(50, y, line[:cut])
            y -= 15
            if y < 60:
                c.showPage()
                y = height - 60
            line = line[cut:]
            if not line:
                break
    c.save()


async def main():
    (HERE / "pdfs").mkdir(exist_ok=True)
    (HERE / "results").mkdir(exist_ok=True)
    for md in sorted((ROOT / "data" / "samples").glob("resume_*.md")):
        pdf = HERE / "pdfs" / f"{md.stem}.pdf"
        make_pdf(md, pdf)
        text = resume_parser.extract_text(pdf.read_bytes())
        source = md.read_text(encoding="utf-8")
        start = time.perf_counter()
        data = await resume_parser.structure_resume(text)
        out = {
            "source": f"data/samples/{md.name}",
            "extracted_chars": len(text),
            "source_chars": len(source),
            "llm_ms": round((time.perf_counter() - start) * 1000),
            "model": os.getenv("LLM_MODEL") or "gpt-4o-mini",
            "prompt_version": resume_parser.PROMPT_VERSION,
            "result": data,
        }
        (HERE / "results" / f"{md.stem}.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
        print(md.stem, "ok", out["extracted_chars"], "chars,", out["llm_ms"], "ms")


asyncio.run(main())
