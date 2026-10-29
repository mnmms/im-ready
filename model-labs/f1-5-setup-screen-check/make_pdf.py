# Fake resume PDF with made-up contact details, to check POST /resumes/redact (F1-5). No API calls.
import sys
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

src, out = sys.argv[1], sys.argv[2]
header = [
    "연락처: 010-1234-5678 | 이메일: dohyun.test@example.com",
    "생년월일: 1995.03.14 (만 31세)",
    "주소: 서울특별시 가상구 가상로 123",
    "포트폴리오: https://github.com/fake-user-0000",
    "",
]
lines = header + [l.replace("**", "").lstrip("#").rstrip() for l in open(src, encoding="utf-8").read().splitlines()]
pdfmetrics.registerFont(TTFont("KR", r"C:\Windows\Fonts\malgun.ttf"))
c = canvas.Canvas(out, pagesize=A4)
w, h = A4
y = h - 60
for line in lines:
    while True:
        cut = len(line)
        while cut > 0 and pdfmetrics.stringWidth(line[:cut], "KR", 10) > w - 100:
            cut -= 1
        c.setFont("KR", 10)
        c.drawString(50, y, line[:cut])
        y -= 15
        if y < 60:
            c.showPage()
            y = h - 60
        line = line[cut:]
        if not line:
            break
c.save()
