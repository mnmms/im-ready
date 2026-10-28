import asyncio
import io
import json
from datetime import date
from types import SimpleNamespace

import pytest
from openai import OpenAIError
from pypdf import PdfWriter

from app import resume_parser, run_log
from app.errors import ApiError


@pytest.fixture(autouse=True)
def logs(monkeypatch):
    rows = {}

    def insert(row):
        rows[f"r{len(rows) + 1}"] = dict(row)
        return f"r{len(rows)}"

    monkeypatch.setattr(run_log, "_insert", insert)
    monkeypatch.setattr(run_log, "_update", lambda rid, row: rows[rid].update(row))
    return rows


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
    text = resume_parser.extract_text(text_pdf("Backend developer, bootcamp graduate", "Skills: Java, Spring Boot, Redis"))
    assert "Backend developer" in text and "Spring Boot" in text


@pytest.mark.parametrize("pdf", [blank_pdf(), b"%PDF-1.4 broken"], ids=["scanned_or_blank", "broken"])
def test_pdf_without_text_raises_no_text_extracted(pdf):
    with pytest.raises(ApiError) as e:
        resume_parser.extract_text(pdf)
    assert e.value.status_code == 422 and e.value.code == "NO_TEXT_EXTRACTED"


def test_contacts_are_masked_but_periods_and_numbers_stay():
    text = "kim.sy@example.com / 010-1234-5678 / +82 10 9876 5432 / 02-123-4567 / 2023.10 - 2023.11 / 응답 300ms"
    masked, _ = resume_parser.redact(text)
    assert "example.com" not in masked and "1234-5678" not in masked and "9876" not in masked and "123-4567" not in masked
    assert masked.count("[전화번호]") == 3 and "[이메일]" in masked
    assert "2023.10 - 2023.11" in masked and "300ms" in masked


RESUME = """박지훈 | AI 엔지니어
성별: 남 · 생년월일: 1995.03.12 (만 31세)
주소: 서울특별시 가상구 가상로 12
jihoon.park@example.com · github.com/example-jihoon · https://blog.example.com/jihoon
주민등록번호 950312-1234567
(주)가상헬스케어 · ML 엔지니어 · 2023.07 - 현재
- 박지훈이 RAG 파이프라인을 설계, 정확도 62%에서 81%로 개선
기술: Python, PyTorch, 백엔드 API"""


def test_redact_removes_personal_details_and_keeps_the_work():
    text, removed = resume_parser.redact(RESUME)
    for secret in ["1995.03.12", "만 31세", "가상로 12", "example.com", "example-jihoon", "950312"]:
        assert secret not in text, secret
    for kept in ["(주)가상헬스케어", "2023.07 - 현재", "62%에서 81%", "Python, PyTorch, 백엔드 API"]:
        assert kept in text, kept
    assert text.startswith("박지훈 | AI 엔지니어")   # names are not redacted (formats vary too much)
    types = {r["type"] for r in removed}
    assert {"이메일", "링크", "주민번호", "생년월일", "나이", "주소"} <= types and "이름" not in types


def test_address_label_needs_a_colon_so_work_history_stays():
    text = "- 주소 검색 API 연동 개발\n- IP 주소 검증 모듈 구현\n거주지: 서울 가상구 가상동"
    masked, removed = resume_parser.redact(text)
    assert "주소 검색 API 연동 개발" in masked and "IP 주소 검증 모듈 구현" in masked
    assert "가상동" not in masked and "거주지: [주소]" in masked
    assert [r["type"] for r in removed] == ["주소"]


def test_schema_is_strict_everywhere():
    def walk(node):
        if node.get("type") == "object":
            assert node["additionalProperties"] is False and set(node["required"]) == set(node["properties"])
            for child in node["properties"].values():
                walk(child)
        if "items" in node:
            walk(node["items"])

    walk(resume_parser.RESUME_SCHEMA)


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
    out = asyncio.run(resume_parser.structure_resume("연락처 010-1234-5678\n기술: Java", client, today=date(2026, 10, 27)))
    assert out == SAMPLE
    sent = client.sent
    assert sent["messages"][1]["content"].startswith("기준일: 2026-10-27")
    assert "010-1234-5678" not in sent["messages"][1]["content"] and "[전화번호]" in sent["messages"][1]["content"]
    assert sent["response_format"]["json_schema"]["strict"] is True and sent["temperature"] == 0


def test_llm_model_setting_reaches_the_resume_call(monkeypatch):
    monkeypatch.setenv("LLM_MODEL", "test-model")
    client = FakeClient(content=json.dumps(SAMPLE, ensure_ascii=False))
    asyncio.run(resume_parser.structure_resume("기술: Java", client))
    assert client.sent["model"] == "test-model"


def test_run_log_links_the_session_and_keeps_counts_not_the_resume(logs):
    client = FakeClient(content=json.dumps(SAMPLE, ensure_ascii=False))
    asyncio.run(resume_parser.structure_resume("연락처 010-1234-5678\n기술: Java", client, session_id="s-1", user_id="u-1"))
    row = logs["r1"]
    assert (row["node"], row["prompt_version"], row["session_id"], row["user_id"]) == (
        "resume_structuring", resume_parser.PROMPT_VERSION, "s-1", "u-1")
    assert row["status"] == "success" and row["output_summary"]["skills"] == 1
    dumped = json.dumps(row, ensure_ascii=False)
    assert "Java" not in dumped and "010-1234-5678" not in dumped and "sha256" in dumped


def test_llm_failure_is_logged_as_failed(logs):
    with pytest.raises(ApiError):
        asyncio.run(resume_parser.structure_resume("기술: Java", FakeClient(error=OpenAIError("down"))))
    assert logs["r1"]["status"] == "failed"


@pytest.mark.parametrize("client", [FakeClient(error=OpenAIError("down")), FakeClient(content="not json")],
                         ids=["api_error", "bad_json"])
def test_llm_failure_raises_llm_failed(client):
    with pytest.raises(ApiError) as e:
        asyncio.run(resume_parser.structure_resume("기술: Java", client))
    assert e.value.status_code == 502 and e.value.code == "LLM_FAILED"


# --- POST /resumes/redact, POST /resumes/structure ------------------------------------------------------

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402

api = TestClient(app)
AUTH = {"Authorization": "Bearer test-token"}


def post_pdf(content, headers=AUTH):
    return api.post("/resumes/redact", files={"file": ("resume.pdf", content, "application/pdf")}, headers=headers)


def test_redact_endpoint_returns_text_and_removed_without_calling_the_llm(monkeypatch):
    async def must_not_run(*args, **kwargs):
        raise AssertionError("the LLM must not be called before the user confirms")

    monkeypatch.setattr(resume_parser, "structure_resume", must_not_run)
    res = post_pdf(text_pdf("Contact kim@example.com 010-1234-5678", "Skills: Java, Spring Boot"))
    assert res.status_code == 200
    body = res.json()
    assert "[이메일]" in body["text"] and "[전화번호]" in body["text"] and "Spring Boot" in body["text"]
    assert {"type": "이메일", "value": "kim@example.com"} in body["removed"]


def test_redact_endpoint_cuts_text_to_the_limit_the_next_steps_accept(monkeypatch):
    async def fake_structure(text, client=None, today=None):
        return SAMPLE

    monkeypatch.setattr(resume_parser, "extract_text", lambda pdf: "가나다 " * 8000)   # 32,000 chars
    monkeypatch.setattr(resume_parser, "structure_resume", fake_structure)
    body = post_pdf(b"%PDF-1.4").json()
    assert len(body["text"]) == resume_parser.MAX_TEXT_CHARS and body["truncated"] is True
    confirmed = api.post("/resumes/structure", json={"text": body["text"]}, headers=AUTH)
    assert confirmed.status_code == 200   # the cut text is not rejected for its length


def test_redact_endpoint_does_not_flag_a_short_resume_as_truncated():
    assert post_pdf(text_pdf("Skills: Java, Spring Boot, MySQL")).json()["truncated"] is False


def test_structure_endpoint_returns_structured_resume(monkeypatch):
    async def fake_structure(text, client=None, today=None):
        assert "Spring" in text
        return SAMPLE

    monkeypatch.setattr(resume_parser, "structure_resume", fake_structure)
    res = api.post("/resumes/structure", json={"text": "[이름] | 백엔드\n기술: Java, Spring, MySQL"}, headers=AUTH)
    assert res.status_code == 200
    assert res.json() == {"prompt_version": resume_parser.PROMPT_VERSION, "resume": SAMPLE}


def test_structure_resume_redacts_text_typed_back_in():
    client = FakeClient(content=json.dumps(SAMPLE, ensure_ascii=False))
    asyncio.run(resume_parser.structure_resume("다시 넣은 연락처 kim@example.com 010-1234-5678\n기술: Java", client))
    content = client.sent["messages"][1]["content"]
    assert "kim@example.com" not in content and "010-1234-5678" not in content


@pytest.mark.parametrize("content,headers,status,code", [
    (b"hello", AUTH, 400, "INVALID_FILE"),
    (blank_pdf(), AUTH, 422, "NO_TEXT_EXTRACTED"),
    (b"%PDF-1.4", {}, 401, "UNAUTHORIZED"),
], ids=["not_pdf", "scanned", "no_token"])
def test_redact_endpoint_errors(content, headers, status, code):
    res = post_pdf(content, headers)
    assert res.status_code == status and res.json()["error"]["code"] == code


def test_structure_endpoint_rejects_too_short_text():
    res = api.post("/resumes/structure", json={"text": "짧음"}, headers=AUTH)
    assert res.status_code == 400 and res.json()["error"]["code"] == "INVALID_REQUEST"
