import asyncio
import io
import json
from datetime import date
from types import SimpleNamespace

import pytest
from openai import OpenAIError
from pypdf import PdfWriter

from app import resume
from app.errors import ApiError


def text_pdf(*lines: str) -> bytes:
    """A minimal one-page PDF with ASCII text in Helvetica (enough for pypdf to extract)."""
    body = "BT /F1 12 Tf 72 720 Td 14 TL " + " ".join(f"({x}) Tj T*" for x in lines) + " ET"
    objs = [
        "<< /Type /Catalog /Pages 2 0 R >>",
        "<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
        "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        f"<< /Length {len(body)} >>\nstream\n{body}\nendstream",
    ]
    out, offsets = "%PDF-1.4\n", []
    for i, o in enumerate(objs, 1):
        offsets.append(len(out))
        out += f"{i} 0 obj\n{o}\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n" + "".join(f"{o:010d} 00000 n \n" for o in offsets)
    out += f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n"
    return out.encode("latin-1")


def blank_pdf() -> bytes:
    w = PdfWriter()
    w.add_blank_page(width=612, height=792)
    buf = io.BytesIO()
    w.write(buf)
    return buf.getvalue()


def test_extract_text_reads_a_text_pdf():
    text = resume.extract_text(text_pdf("Backend developer, bootcamp graduate", "Skills: Java, Spring Boot, Redis"))
    assert "Backend developer" in text and "Spring Boot" in text


@pytest.mark.parametrize("pdf", [blank_pdf(), b"%PDF-1.4 broken"], ids=["scanned_or_blank", "broken"])
def test_pdf_without_text_raises_no_text_extracted(pdf):
    with pytest.raises(ApiError) as e:
        resume.extract_text(pdf)
    assert e.value.status_code == 422 and e.value.code == "NO_TEXT_EXTRACTED"


def test_contacts_are_masked_but_periods_and_numbers_stay():
    text = "kim.sy@example.com / 010-1234-5678 / +82 10 9876 5432 / 02-123-4567 / 2023.10 - 2023.11 / 응답 300ms"
    masked = resume.mask_contacts(text)
    assert "example.com" not in masked and "1234-5678" not in masked and "9876" not in masked and "123-4567" not in masked
    assert masked.count("[전화번호]") == 3 and "[이메일]" in masked
    assert "2023.10 - 2023.11" in masked and "300ms" in masked


def test_schema_is_strict_everywhere():
    def walk(node):
        if node.get("type") == "object":
            assert node["additionalProperties"] is False and set(node["required"]) == set(node["properties"])
            for child in node["properties"].values():
                walk(child)
        if "items" in node:
            walk(node["items"])

    walk(resume.RESUME_SCHEMA)


class FakeClient:
    def __init__(self, content=None, error=None):
        self.sent, self.content, self.error = None, content, error
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self.create))

    async def create(self, **kwargs):
        self.sent = kwargs
        if self.error:
            raise self.error
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=self.content))])


SAMPLE = {"summary": "부트캠프 출신 신입 백엔드 개발자", "total_experience_months": 0, "education": [], "experiences": [],
          "projects": [], "skills": ["Java"], "certifications": []}


def test_structure_resume_sends_masked_text_with_the_strict_schema():
    client = FakeClient(content=json.dumps(SAMPLE, ensure_ascii=False))
    out = asyncio.run(resume.structure_resume("연락처 010-1234-5678\n기술: Java", client, today=date(2026, 10, 27)))
    assert out == SAMPLE
    sent = client.sent
    assert sent["messages"][1]["content"].startswith("기준일: 2026-10-27")
    assert "010-1234-5678" not in sent["messages"][1]["content"] and "[전화번호]" in sent["messages"][1]["content"]
    assert sent["response_format"]["json_schema"]["strict"] is True and sent["temperature"] == 0


@pytest.mark.parametrize("client", [FakeClient(error=OpenAIError("down")), FakeClient(content="not json")],
                         ids=["api_error", "bad_json"])
def test_llm_failure_raises_llm_failed(client):
    with pytest.raises(ApiError) as e:
        asyncio.run(resume.structure_resume("기술: Java", client))
    assert e.value.status_code == 502 and e.value.code == "LLM_FAILED"


# --- POST /resumes/parse ---------------------------------------------------------------------------------

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402

api = TestClient(app)
AUTH = {"Authorization": "Bearer test-token"}


def post_resume(content, headers=AUTH):
    return api.post("/resumes/parse", files={"file": ("resume.pdf", content, "application/pdf")}, headers=headers)


def test_parse_endpoint_returns_structured_resume(monkeypatch):
    async def fake_structure(text, client=None, today=None):
        assert "Spring Boot" in text
        return SAMPLE

    monkeypatch.setattr(resume, "structure_resume", fake_structure)
    res = post_resume(text_pdf("Skills: Java, Spring Boot, Redis, MySQL, Git"))
    assert res.status_code == 200
    assert res.json() == {"prompt_version": resume.PROMPT_VERSION, "resume": SAMPLE}


@pytest.mark.parametrize("content,headers,status,code", [
    (b"hello", AUTH, 400, "INVALID_FILE"),
    (blank_pdf(), AUTH, 422, "NO_TEXT_EXTRACTED"),
    (b"%PDF-1.4", {}, 401, "UNAUTHORIZED"),
], ids=["not_pdf", "scanned", "no_token"])
def test_parse_endpoint_errors(content, headers, status, code):
    res = post_resume(content, headers)
    assert res.status_code == status and res.json()["error"]["code"] == code
