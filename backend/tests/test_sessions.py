import asyncio
import json
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app import rubric, run_log, sessions
from postgrest.exceptions import APIError

from app.errors import ApiError
from app.main import app

client = TestClient(app)

AUTH = {"Authorization": "Bearer test-token"}
RESUME_TEXT = "가상 이력서: 백엔드 개발자, 가상회사 2022.03-현재, 기술 Java Spring"
base_form_without_posting = {"job": "ai_engineer", "persona": "friendly", "mode": "practice", "resume_text": RESUME_TEXT}
base_form = base_form_without_posting | {"job_posting_text": "가상 공고: AI 엔지니어"}
AUDIO = ("answer.webm", b"fake-webm", "audio/webm")


class FakeQuery:
    """The slice of the supabase query builder that sessions.py uses, backed by in-memory lists."""

    DEFAULTS = {"sessions": {"status": "in_progress"}, "attempts": {"attempted_at": "2026-10-27T00:00:00+00:00"}}

    def __init__(self, db, table):
        self.db, self.rows, self.table = db, db.tables.setdefault(table, []), table
        self.filters, self.op = [], ("select", None)

    def select(self, _columns):
        return self

    def eq(self, column, value):
        self.filters.append((column, lambda v, want=value: v == want))
        return self

    def in_(self, column, values):
        self.filters.append((column, lambda v, allowed=list(values): v in allowed))
        return self

    def insert(self, data):
        self.op = ("insert", data)
        return self

    def upsert(self, data):
        self.op = ("upsert", data)
        return self

    def update(self, data):
        self.op = ("update", data)
        return self

    def delete(self):
        self.op = ("delete", None)
        return self

    def execute(self):
        kind, data = self.op
        if kind == "insert" and self.table in self.db.fail_insert:
            raise RuntimeError(f"insert into {self.table} failed")
        if kind == "insert" and self.table in self.db.insert_error:
            raise self.db.insert_error[self.table]
        matched = [r for r in self.rows if all(ok(r.get(c)) for c, ok in self.filters)]
        if kind == "select":
            out = matched
        elif kind == "delete":
            self.rows[:] = [r for r in self.rows if r not in matched]
            out = matched
        elif kind == "update":
            for r in matched:
                r.update(data)
            out = matched
        else:
            out = []
            for row in data if isinstance(data, list) else [data]:
                if kind == "upsert":
                    self.rows[:] = [r for r in self.rows if r["id"] != row["id"]]
                new = {"id": str(uuid4())} | self.DEFAULTS.get(self.table, {}) | row
                self.rows.append(new)
                out.append(new)
        return type("Result", (), {"data": [dict(r) for r in out]})


class FakeDb:
    def __init__(self):
        self.tables, self.fail_insert, self.insert_error = {}, set(), {}

    def table(self, name):
        return FakeQuery(self, name)


@pytest.fixture(autouse=True)
def db(monkeypatch):
    fake = FakeDb()
    monkeypatch.setattr(sessions, "get_db", lambda: fake)
    sessions.ensure_competencies.cache_clear()
    return fake


@pytest.fixture(autouse=True)
def posting(monkeypatch):
    """Stands in for F1-3 (Wanted + LLM). `source` follows the module: an ID wins unless `wanted_down` is set."""
    state = {"wanted_down": False, "error": None, "session_id": None}

    async def fake_structure_posting(posting_id=None, text=None, *, session_id=None, **_):
        state["session_id"] = session_id
        if state["error"]:
            raise state["error"]
        source = "wanted" if (posting_id or "").strip() and not state["wanted_down"] else "text"
        return {"source": source, "posting_id": posting_id if source == "wanted" else None, "main_tasks": ["가상 업무"]}

    monkeypatch.setattr(sessions, "structure_posting", fake_structure_posting)
    return state


@pytest.fixture(autouse=True)
def llm(monkeypatch):
    """Stands in for resume structuring (F1-2) and question generation (F1-4)."""
    state = {"resume_error": None, "questions_error": None, "session_ids": []}

    async def fake_structure_resume(text, *, session_id=None, **_):
        state["resume_text"] = text
        state["session_ids"].append(session_id)
        await asyncio.sleep(0.05)   # still running when a fast posting failure comes back
        state["resume_done"] = True
        if state["resume_error"]:
            raise state["resume_error"]
        return {"experiences": ["가상 경험"]}

    async def fake_generate_questions(job, resume, posting, *, persona=None, session_id=None, **_):
        state["questions_input"] = (resume, posting)
        state["persona"] = persona
        state["session_ids"].append(session_id)
        if state["questions_error"]:
            raise state["questions_error"]
        return [{"competency_id": c["id"], "text": f"가상 질문 {i}", "resume_basis": None, "posting_basis": None}
                for i, c in enumerate(rubric.load(job)["competencies"], start=1)]

    monkeypatch.setattr(sessions, "structure_resume", fake_structure_resume)
    monkeypatch.setattr(sessions, "generate_questions", fake_generate_questions)
    return state


@pytest.fixture(autouse=True)
def answer_pipeline(monkeypatch):
    """Stands in for STT (F2-4), voice metrics (F3-3) and BARS evaluation (F3-4)."""
    state = {"stt_error": None, "eval_error": None, "calls": []}
    words = [{"word": "저는", "start": 0.0, "end": 0.4}, {"word": "리더를", "start": 0.5, "end": 1.0}]

    async def fake_transcribe(audio, *, user_id=None, session_id=None, **_):
        state["calls"].append(("stt", audio, session_id))
        if state["stt_error"]:
            raise state["stt_error"]
        return {"text": "저는 리더를", "words": words}

    def fake_decode_and_measure(data, w):
        state["calls"].append(("metrics", w))
        return {"speech_rate_wpm": 120}

    async def fake_evaluate(job, competency_id, question, transcript, *, user_id=None, session_id=None, **_):
        state["calls"].append(("evaluation", job, competency_id, question, transcript))
        if state["eval_error"]:
            raise state["eval_error"]
        return {"star": {"s": True, "t": False, "a": True, "r": False},
                "competency": {"competency_id": competency_id, "score": 3, "evidence": ["저는 리더를"], "comment": "가상 코멘트"},
                "weakness_tags": [f"{competency_id}.no_root_cause"],
                "rubric_version": "v1", "prompt_version": "v-test", "llm_model": "m-test"}

    async def fake_feedback(job, competency_id, question, transcript, evaluation, metrics, previous, persona, **_):
        state["calls"].append(("feedback", previous and previous["attempt_no"], persona))
        return {"strengths": [], "improvements": ["가상 보완점"], "guide": "가상 가이드",
                "previous_attempt": previous and {"attempt": previous["attempt_no"]}}

    async def fake_report(job, competency_id, question, attempts, **_):
        state["calls"].append(("report", len(attempts)))
        return {"attempts_count": len(attempts), "trend": [], "weaknesses": {"resolved": [], "remaining": []},
                "summary": "가상 요약", "practice": [], "last_feedback": attempts[-1]["feedback"]}

    monkeypatch.setattr(sessions, "transcribe", fake_transcribe)
    monkeypatch.setattr(sessions, "_decode_and_measure", fake_decode_and_measure)
    monkeypatch.setattr(sessions, "evaluate_answer", fake_evaluate)
    monkeypatch.setattr(sessions, "generate_feedback", fake_feedback)
    monkeypatch.setattr(sessions, "build_report", fake_report)
    return state


def post_session(form=base_form, headers=AUTH):
    return client.post("/sessions", data=form, headers=headers)


def post_answer(session_id, question_id, file=AUDIO):
    return client.post(f"/sessions/{session_id}/answers", data={"question_id": question_id}, files={"audio": file}, headers=AUTH)


def end(session_id, reason="user_stop"):
    return client.post(f"/sessions/{session_id}/end", data={"end_reason": reason}, headers=AUTH)


def test_create_session_returns_five_questions():
    res = post_session()
    assert res.status_code == 201
    body = res.json()
    assert (body["job"], body["persona"], body["mode"]) == ("ai_engineer", "friendly", "practice")
    assert len(body["questions"]) == 5
    assert set(body["questions"][0]) == {"id", "competency_id", "text"}


def test_create_session_saves_session_questions_and_competencies(db):
    body = post_session().json()
    (session,) = db.tables["sessions"]
    assert session["id"] == body["session_id"]
    assert (session["user_id"], session["rubric_version"], session["posting_source"]) == (sessions.DEV_USER_ID, "v1", "text")
    saved = sorted(db.tables["questions"], key=lambda q: q["position"])
    assert [q["position"] for q in saved] == [1, 2, 3, 4, 5]
    assert [q["id"] for q in saved] == [q["id"] for q in body["questions"]]
    # every question points at a competency row copied from the rubric (FK questions.competency_id)
    assert {q["competency_id"] for q in saved} == {c["id"] for c in db.tables["competencies"]}
    tags = db.tables["weakness_tags"]   # weakness_tags.competency_id references competencies
    assert tags and {t["competency_id"] for t in tags} == {c["id"] for c in db.tables["competencies"]}


@pytest.mark.parametrize("headers", [{}, {"Authorization": "Bearer "}, {"Authorization": "Basic abc"}])
def test_create_session_rejects_missing_or_bad_token(headers):
    res = post_session(headers=headers)
    assert res.status_code == 401
    assert res.json()["error"]["code"] == "UNAUTHORIZED"


def test_missing_token_wins_over_invalid_form():
    res = post_session(form={"job": "server_dev"}, headers={})
    assert res.status_code == 401


@pytest.mark.parametrize("posting", [{}, {"job_posting_text": "   "}])
def test_create_session_requires_job_posting(posting):
    res = post_session(form=base_form_without_posting | posting)
    assert res.status_code == 400
    assert res.json()["error"]["code"] == "JOB_POSTING_REQUIRED"


def test_create_session_accepts_job_posting_id_only(db):
    res = post_session(form=base_form_without_posting | {"job_posting_id": "123456"})
    assert res.status_code == 201
    assert db.tables["sessions"][0]["posting_source"] == "wanted"


def test_create_session_saves_structured_posting(db):
    post_session()
    session = db.tables["sessions"][0]
    assert session["posting_structured"] == {"source": "text", "posting_id": None, "main_tasks": ["가상 업무"]}


def test_posting_source_is_text_when_wanted_falls_back(db, posting):
    posting["wanted_down"] = True
    post_session(form=base_form | {"job_posting_id": "123456"})
    assert db.tables["sessions"][0]["posting_source"] == "text"


def test_failed_posting_leaves_no_session(db, posting):
    posting["error"] = ApiError(502, "JOB_POSTING_FAILED", "원티드 공고를 가져오지 못했습니다.")
    res = post_session(form=base_form_without_posting | {"job_posting_id": "1"})
    assert (res.status_code, res.json()["error"]["code"]) == (502, "JOB_POSTING_FAILED")
    assert db.tables["sessions"] == []
    assert posting["session_id"]   # the row existed while structuring, so its run_logs could point at it


def test_failed_posting_cancels_resume_structuring(posting, llm):
    posting["error"] = ApiError(502, "JOB_POSTING_FAILED", "원티드 공고를 가져오지 못했습니다.")

    async def run():
        with pytest.raises(ApiError):
            await sessions.create_session(RESUME_TEXT, "ai_engineer", "friendly", "real", "1", None)
        await asyncio.sleep(0.1)   # the same loop keeps going, so an uncancelled resume call would finish here

    asyncio.run(run())
    assert "resume_done" not in llm


def test_posting_is_structured_with_the_saved_session_id(db, posting):
    body = post_session().json()
    assert posting["session_id"] == body["session_id"] == db.tables["sessions"][0]["id"]


def test_failed_question_insert_leaves_no_session(db):
    db.fail_insert.add("questions")
    with pytest.raises(RuntimeError):   # TestClient re-raises unhandled errors; the server answers 500
        post_session()
    assert db.tables["sessions"] == []


def test_resume_is_structured_and_questions_come_from_generation(db, llm):
    body = post_session().json()
    session = db.tables["sessions"][0]
    assert session["resume_structured"] == {"experiences": ["가상 경험"]}
    assert "resume_text" not in session   # only the structured resume is stored
    assert llm["resume_text"] == RESUME_TEXT
    assert llm["session_ids"] == [body["session_id"]] * 2
    assert llm["questions_input"] == ({"experiences": ["가상 경험"]}, session["posting_structured"])
    assert [q["text"] for q in body["questions"]] == [f"가상 질문 {i}" for i in range(1, 6)]
    assert llm["persona"] == "friendly"   # questions are worded in the chosen interviewer's voice (F6-1)


@pytest.mark.parametrize("step", ["resume_error", "questions_error"])
def test_failed_resume_or_question_generation_leaves_no_session(db, llm, step):
    llm[step] = ApiError(502, "LLM_FAILED", "실패")
    res = post_session()
    assert (res.status_code, res.json()["error"]["code"]) == (502, "LLM_FAILED")
    assert db.tables["sessions"] == []


@pytest.mark.parametrize("resume_text", [None, "짧음", "가" * 20001], ids=["missing", "too_short", "too_long"])
def test_create_session_requires_confirmed_resume_text_of_valid_length(resume_text):
    form = {k: v for k, v in base_form.items() if k != "resume_text"}
    if resume_text is not None:
        form["resume_text"] = resume_text
    res = post_session(form=form)
    assert res.status_code == 400
    assert res.json()["error"]["code"] == "INVALID_REQUEST"


@pytest.mark.parametrize("override", [{"job": "server_dev"}, {"persona": "nice"}, {"mode": "test"}])
def test_create_session_rejects_unknown_enum(override):
    res = post_session(form=base_form | override)
    assert res.status_code == 400
    assert res.json()["error"]["code"] == "INVALID_REQUEST"


def test_answers_are_saved_as_numbered_attempts(db):
    body = post_session().json()
    q1, q2 = body["questions"][0], body["questions"][1]
    first, second, other = (post_answer(body["session_id"], q["id"]).json() for q in (q1, q1, q2))
    assert (first["attempt"], second["attempt"], other["attempt"]) == (1, 2, 1)
    assert first["rubric_version"] == "v1"
    row = next(a for a in db.tables["attempts"] if a["id"] == second["answer_id"])
    assert (row["question_id"], row["competency_id"], row["mode"], row["user_id"]) == (
        q1["id"], q1["competency_id"], "practice", sessions.DEV_USER_ID)


def test_answer_runs_stt_metrics_and_evaluation_and_stores_them(db, answer_pipeline):
    body = post_session().json()
    q = body["questions"][0]
    res = post_answer(body["session_id"], q["id"]).json()
    assert res["transcript"]["text"] == "저는 리더를" and len(res["transcript"]["words"]) == 2
    assert res["metrics"] == {"speech_rate_wpm": 120}
    assert res["evaluation"]["competency"]["score"] == 3 and res["evaluation"]["star"]["a"] is True
    assert res["feedback"]["guide"] == "가상 가이드" and res["vision"] is None   # no camera summary sent
    # the metrics read STT's words, the evaluation reads the question text and STT's transcript
    assert [c[0] for c in answer_pipeline["calls"]] == ["stt", "metrics", "evaluation", "feedback"]
    assert answer_pipeline["calls"][1][1] == res["transcript"]["words"]
    assert answer_pipeline["calls"][2][1:] == ("ai_engineer", q["competency_id"], q["text"], "저는 리더를")
    (row,) = db.tables["attempts"]
    assert (row["transcript_text"], row["transcript_words"], row["metrics"]) == ("저는 리더를", res["transcript"]["words"], res["metrics"])
    assert (row["evaluation"], row["score"], row["feedback"]) == (res["evaluation"], 3, res["feedback"])
    assert row["weakness_tags"] == [f"{q['competency_id']}.no_root_cause"] and "weakness_tags" not in res["evaluation"]
    assert (row["stt_model"], row["metrics_module"], row["llm_model"], row["prompt_version"]) == ("whisper-1", "v1", "m-test", "v-test")


VISION = {"gaze": {"front_ratio": 0.82, "away_count": 1},
          "posture": {"shoulder_tilt_deg": 2.1, "head_tilt_deg": 1.4, "tilted_ratio": 0.12},
          "face_ratio": 0.98, "seconds": 31.4, "module": "v2"}
VISION_V1 = VISION | {"posture": {"shoulder_tilt_deg": 2.1}, "module": "v1"}


def test_a_v1_vision_summary_is_still_stored_as_sent(db):
    body = post_session().json()
    res = client.post(f"/sessions/{body['session_id']}/answers", headers=AUTH, files={"audio": AUDIO},
                      data={"question_id": body["questions"][0]["id"], "vision": json.dumps(VISION_V1)})
    assert res.status_code == 200 and db.tables["attempts"][0]["vision"] == VISION_V1


def test_answer_stores_and_returns_the_vision_summary(db):
    body = post_session().json()
    res = client.post(f"/sessions/{body['session_id']}/answers", headers=AUTH, files={"audio": AUDIO},
                      data={"question_id": body["questions"][0]["id"], "vision": json.dumps(VISION)})
    assert res.status_code == 200 and res.json()["vision"] == VISION
    (row,) = db.tables["attempts"]
    assert row["vision"] == VISION


@pytest.mark.parametrize("bad", [
    "not json",
    json.dumps(VISION | {"frames": [[0.1, 0.2]]}),                       # per-frame values are never stored
    json.dumps(VISION | {"gaze": {"front_ratio": 1.4, "away_count": 1}}),  # out of range
    json.dumps({k: v for k, v in VISION.items() if k != "module"}),
    json.dumps(VISION | {"posture": {"shoulder_tilt_deg": 2.1, "tilted_ratio": 1.5}}),  # a share over 1
])
def test_malformed_vision_is_400_before_any_paid_call(db, answer_pipeline, bad):
    body = post_session().json()
    res = client.post(f"/sessions/{body['session_id']}/answers", headers=AUTH, files={"audio": AUDIO},
                      data={"question_id": body["questions"][0]["id"], "vision": bad})
    assert (res.status_code, res.json()["error"]["code"]) == (400, "INVALID_REQUEST")
    assert answer_pipeline["calls"] == [] and db.tables.get("attempts", []) == []


@pytest.mark.parametrize("step", ["stt_error", "eval_error"])
def test_failed_stt_or_evaluation_saves_no_attempt(db, answer_pipeline, step):
    answer_pipeline[step] = ApiError(502, "STT_FAILED", "실패")
    body = post_session(form=base_form | {"mode": "real"}).json()
    qid = body["questions"][0]["id"]
    assert post_answer(body["session_id"], qid).status_code == 502
    assert db.tables.get("attempts", []) == []
    answer_pipeline[step] = None
    assert post_answer(body["session_id"], qid).status_code == 200   # real mode has one attempt, and it was not used up


@pytest.fixture
def logged_pipeline(db, answer_pipeline, monkeypatch):
    """The fake STT and evaluation write run_logs rows through the real log_node, into the same fake DB."""
    monkeypatch.setattr(run_log, "get_db", lambda: db)
    stt, evaluate, feedback = sessions.transcribe, sessions.evaluate_answer, sessions.generate_feedback

    async def logged_transcribe(audio, **kw):
        async with run_log.log_node("stt", session_id=kw.get("session_id")):
            return await stt(audio, **kw)

    async def logged_evaluate(*args, **kw):
        async with run_log.log_node("answer_evaluation", session_id=kw.get("session_id")):
            return await evaluate(*args, **kw)

    async def logged_feedback(*args, **kw):
        async with run_log.log_node("answer_feedback", session_id=kw.get("session_id")):
            return await feedback(*args, **kw)

    monkeypatch.setattr(sessions, "transcribe", logged_transcribe)
    monkeypatch.setattr(sessions, "evaluate_answer", logged_evaluate)
    monkeypatch.setattr(sessions, "generate_feedback", logged_feedback)
    return answer_pipeline


def test_answer_links_its_stt_evaluation_and_feedback_logs_to_the_attempt(db, logged_pipeline):
    body = post_session().json()
    first = post_answer(body["session_id"], body["questions"][0]["id"]).json()
    second = post_answer(body["session_id"], body["questions"][1]["id"]).json()
    logs = db.tables["run_logs"]
    assert [(r["node"], r["attempt_id"]) for r in logs] == [
        ("stt", first["answer_id"]), ("answer_evaluation", first["answer_id"]), ("answer_feedback", first["answer_id"]),
        ("stt", second["answer_id"]), ("answer_evaluation", second["answer_id"]), ("answer_feedback", second["answer_id"]),
    ]


def test_failed_answer_leaves_its_logs_without_an_attempt(db, logged_pipeline):
    logged_pipeline["eval_error"] = ApiError(502, "LLM_FAILED", "실패")
    body = post_session().json()
    assert post_answer(body["session_id"], body["questions"][0]["id"]).status_code == 502
    logs = db.tables["run_logs"]
    assert [(r["node"], r["status"], r["attempt_id"]) for r in logs] == [("stt", "success", None), ("answer_evaluation", "failed", None)]


def test_attempt_limit_is_checked_before_stt(answer_pipeline):
    body = post_session(form=base_form | {"mode": "real"}).json()
    qid = body["questions"][0]["id"]
    post_answer(body["session_id"], qid)
    answer_pipeline["calls"].clear()
    assert post_answer(body["session_id"], qid).status_code == 409
    assert answer_pipeline["calls"] == []


@pytest.mark.parametrize(("mode", "limit"), [("practice", 5), ("real", 1)])
def test_attempt_limit_per_mode(mode, limit):
    body = post_session(form=base_form | {"mode": mode}).json()
    qid = body["questions"][0]["id"]
    for _ in range(limit):
        assert post_answer(body["session_id"], qid).status_code == 200
    res = post_answer(body["session_id"], qid)
    assert res.status_code == 409
    assert res.json()["error"]["code"] == "ATTEMPT_LIMIT_EXCEEDED"


def test_parallel_upload_hitting_unique_attempt_is_a_409(db):
    body = post_session(form=base_form | {"mode": "real"}).json()
    # what PostgREST raises when the other upload already took attempt 1 between our count and insert
    db.insert_error["attempts"] = APIError({"code": "23505", "message": "duplicate key value violates unique constraint"})
    res = post_answer(body["session_id"], body["questions"][0]["id"])
    assert (res.status_code, res.json()["error"]["code"]) == (409, "ATTEMPT_LIMIT_EXCEEDED")


def test_other_db_error_on_answer_stays_a_500(db):
    body = post_session().json()
    db.insert_error["attempts"] = APIError({"code": "08006", "message": "connection failure"})
    with pytest.raises(APIError):   # TestClient re-raises unhandled errors; the server answers 500
        post_answer(body["session_id"], body["questions"][0]["id"])


def test_answer_rejects_question_of_another_session():
    a, b = post_session().json(), post_session().json()
    res = post_answer(a["session_id"], b["questions"][0]["id"])
    assert res.status_code == 404


@pytest.mark.parametrize("session_id", [str(uuid4()), "s_001"])
def test_answer_to_unknown_or_malformed_session(session_id):
    res = post_answer(session_id, str(uuid4()))
    assert res.status_code in (400, 404)


def test_answer_rejects_empty_audio():
    body = post_session().json()
    res = post_answer(body["session_id"], body["questions"][0]["id"], file=("answer.webm", b"", "audio/webm"))
    assert res.status_code == 400
    assert res.json()["error"]["code"] == "INVALID_AUDIO"


def test_end_session_then_no_more_answers(db):
    body = post_session().json()
    res = end(body["session_id"], "time_limit")
    assert res.status_code == 200
    assert (res.json()["status"], res.json()["end_reason"]) == ("ended", "time_limit")
    assert db.tables["sessions"][0]["ended_at"]
    assert post_answer(body["session_id"], body["questions"][0]["id"]).json()["error"]["code"] == "SESSION_ENDED"
    assert end(body["session_id"]).status_code == 409


def test_end_session_rejects_unknown_reason():
    body = post_session().json()
    assert end(body["session_id"], "bored").json()["error"]["code"] == "INVALID_REQUEST"


@pytest.fixture
def tts(monkeypatch):
    """Stands in for F2-2 synthesize and records what it was asked to read."""
    calls = []

    async def fake_synthesize(text, **ids):
        calls.append((text, ids))
        return b"ID3audio"

    monkeypatch.setattr(sessions, "synthesize", fake_synthesize)
    return calls


def get_audio(session_id, question_id, headers=AUTH):
    return client.get(f"/sessions/{session_id}/questions/{question_id}/audio", headers=headers)


def test_question_audio_reads_the_stored_question(tts):
    body = post_session().json()
    q = body["questions"][1]
    res = get_audio(body["session_id"], q["id"])
    assert (res.status_code, res.headers["content-type"], res.content) == (200, "audio/mpeg", b"ID3audio")
    assert tts == [(q["text"], {"user_id": sessions.DEV_USER_ID, "session_id": body["session_id"]})]


def test_question_audio_still_plays_after_the_session_ends(tts):
    body = post_session().json()
    end(body["session_id"])
    assert get_audio(body["session_id"], body["questions"][0]["id"]).status_code == 200


def test_question_audio_rejects_question_of_another_session(tts):
    a, b = post_session().json(), post_session().json()
    res = get_audio(a["session_id"], b["questions"][0]["id"])
    assert (res.status_code, res.json()["error"]["code"]) == (404, "NOT_FOUND")
    assert get_audio(str(uuid4()), a["questions"][0]["id"]).status_code == 404
    assert tts == []


def test_question_audio_needs_a_token(tts):
    body = post_session().json()
    assert get_audio(body["session_id"], body["questions"][0]["id"], headers={}).status_code == 401


def test_practice_feedback_compares_with_the_previous_attempt_in_the_session_persona(answer_pipeline):
    body = post_session(form=base_form | {"persona": "strict"}).json()
    qid = body["questions"][0]["id"]
    first, second = post_answer(body["session_id"], qid).json(), post_answer(body["session_id"], qid).json()
    feedback_calls = [c for c in answer_pipeline["calls"] if c[0] == "feedback"]
    assert feedback_calls == [("feedback", None, "strict"), ("feedback", 1, "strict")]
    assert first["feedback"]["previous_attempt"] is None and second["feedback"]["previous_attempt"] == {"attempt": 1}


def test_real_mode_answer_has_no_feedback(db, answer_pipeline):
    body = post_session(form=base_form | {"mode": "real"}).json()
    res = post_answer(body["session_id"], body["questions"][0]["id"]).json()
    assert res["feedback"] is None and db.tables["attempts"][0]["feedback"] is None
    assert "feedback" not in [c[0] for c in answer_pipeline["calls"]]


def get_report(session_id, question_id, headers=AUTH):
    return client.get(f"/sessions/{session_id}/questions/{question_id}/report", headers=headers)


def test_question_report_is_made_once_and_remade_after_a_new_attempt(db, answer_pipeline):
    body = post_session().json()
    qid = body["questions"][0]["id"]
    post_answer(body["session_id"], qid)
    first = get_report(body["session_id"], qid)
    assert first.status_code == 200
    assert (first.json()["question_id"], first.json()["attempts_count"], first.json()["summary"]) == (qid, 1, "가상 요약")
    get_report(body["session_id"], qid)   # read from reports, no second LLM call
    assert [c for c in answer_pipeline["calls"] if c[0] == "report"] == [("report", 1)]
    (row,) = db.tables["reports"]
    assert (row["type"], row["question_id"], row["session_id"], row["prompt_version"]) == ("question", qid, body["session_id"], sessions.PROMPT_VERSION)

    post_answer(body["session_id"], qid)
    assert get_report(body["session_id"], qid).json()["attempts_count"] == 2
    assert len(db.tables["reports"]) == 1 and db.tables["reports"][0]["content"]["attempts_count"] == 2


def test_question_report_after_the_session_ends(answer_pipeline):
    body = post_session().json()
    qid = body["questions"][0]["id"]
    post_answer(body["session_id"], qid)
    end(body["session_id"])
    assert get_report(body["session_id"], qid).status_code == 200


def test_question_report_needs_an_attempt_a_practice_question_and_a_token():
    body = post_session().json()
    res = get_report(body["session_id"], body["questions"][0]["id"])
    assert (res.status_code, res.json()["error"]["code"]) == (409, "NO_ATTEMPTS")
    real = post_session(form=base_form | {"mode": "real"}).json()
    post_answer(real["session_id"], real["questions"][0]["id"])
    assert get_report(real["session_id"], real["questions"][0]["id"]).status_code == 404
    assert get_report(body["session_id"], real["questions"][0]["id"]).status_code == 404
    assert get_report(body["session_id"], body["questions"][0]["id"], headers={}).status_code == 401


def test_parallel_report_requests_both_succeed(db, answer_pipeline):
    body = post_session().json()
    qid = body["questions"][0]["id"]
    post_answer(body["session_id"], qid)
    # what PostgREST raises when the other request already saved this question's report
    db.insert_error["reports"] = APIError({"code": "23505", "message": "duplicate key value violates unique constraint"})
    assert get_report(body["session_id"], qid).status_code == 200


def test_other_db_error_on_report_stays_a_500(db, answer_pipeline):
    body = post_session().json()
    qid = body["questions"][0]["id"]
    post_answer(body["session_id"], qid)
    db.insert_error["reports"] = APIError({"code": "08006", "message": "connection failure"})
    with pytest.raises(APIError):
        get_report(body["session_id"], qid)
