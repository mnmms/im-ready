# API: 입출력 명세

전체가 **제안**이다. 팀 합의 전이다. 구현 후 실제 구조에 맞춰 갱신하고, 명세를 바꾸면 BE·FE·LLM·음성AI 상대 작업에 미치는 영향을 함께 확인한다. F0-4에서 정하기로 한 [미정] 값은 **[제안: 10.26]**으로 채웠고, 상대 담당자가 확인하면 [확정]으로 바꾼다.

구현 상태 (F2-1, 26.10.27): `backend/app/sessions.py`에 `POST /sessions`, `POST /sessions/{session_id}/answers`, `POST /sessions/{session_id}/end`가 있고 Supabase에 저장한다. F7 전에는 모든 요청을 개발용 사용자 1번(`backend/db/seeds/dev_user.sql`)으로 저장한다. 세션 생성 때 공고를 구조화(F1-3, [구조화된 공고](#구조화된-공고-job_posting-제안-1027))해 `sessions.posting_structured`에 저장한다. 질문 문구는 아직 루브릭 역량마다 하나씩 만든 고정 문구이고 실제 질문 생성은 F1-4에서 바꾼다. 답변은 시도 번호만 매겨 저장하고, 전사·지표·평가·피드백은 F2-4·F3-3·F3-4·F4-1에서 채운다.

## 공통
- 형식: JSON (파일 업로드는 `multipart/form-data`)
- 실시간 통신: 실시간 전사 표시는 하지 않고, 실시간 통신이 필요한 곳에는 WebSocket을 쓴다 [확정: 10.26]. 엔드포인트와 메시지 형식은 처음 쓰는 F4-1(연습 모드 피드백)에서 정한다 [제안: 10.26]. F0-4 골격에는 WebSocket을 쓰는 화면이 없어, 쓰임새 없이 형식을 먼저 정하지 않았다
- 인증: 모든 요청 헤더에 토큰을 담는다 (`Authorization: Bearer <token>`) [제안]
  - **F7 전까지 (임시)** [확정: 10.21]: 로그인된 것으로 가정한다. 브라우저 localStorage에 임의 값을 저장해 토큰으로 쓴다 [확정: 10.22] (F0-4)
  - **F7 이후**: 실제 로그인으로 받은 토큰으로 바꾸고 임시 토큰은 없앤다. 방식은 Supabase Auth [제안] (PRD REQ-11)
- 오류 응답:
```json
{ "error": { "code": "NO_TEXT_EXTRACTED", "message": "이력서에서 텍스트를 추출하지 못했습니다." } }
```
- 공통 오류 코드 [제안: 10.26] (F0-4 구현)
  - 401 `UNAUTHORIZED`: 토큰이 없거나 `Bearer <값>` 형식이 아님. 다른 검사보다 먼저 확인한다
  - 400 `INVALID_REQUEST`: 필수 필드 누락, 허용하지 않는 값(예: 10.26에 제거된 `job=server_dev`). FastAPI 기본 422 응답 대신 위 오류 형식 하나로 통일하려고 400으로 바꿨다
  - 404 `NOT_FOUND`, 405 `METHOD_NOT_ALLOWED`: 없는 주소, 허용하지 않는 요청 방식. 같은 이유로 FastAPI 기본 `{"detail": ...}` 대신 위 형식으로 돌려준다

## 1. 세션 생성 + 질문 생성
관련 요구사항: REQ-01, REQ-06, REQ-08 · 관련 기능: F0, F1(질문 생성), F2(세션 관리), F6

`POST /sessions` (multipart/form-data)

| 필드 | 자료형 | 필수 | 설명 |
|---|---|---|---|
| resume | file (PDF) | 필수 | 텍스트가 있는 PDF |
| job | string | 필수 | `ai_engineer`, `data_scientist` ([확정: 10.26] `server_dev` 제거, `ml_engineer`를 `ai_engineer`로 변경, PRD 2번) |
| job_posting_id | string | 선택 | 원티드 공고 ID. `job_posting_text`와 둘 중 하나는 필수 |
| job_posting_text | string | 선택 | 공고 텍스트 직접 입력 |
| persona | string | 필수 | `friendly`(친절한 관리자), `strict`(엄격한 관리자) [확정: 10.26] (PRD 10번) |
| mode | string | 필수 | `practice`(연습) 또는 `real`(실전) |

응답 `201`

| 필드 | 자료형 | 설명 |
|---|---|---|
| session_id | string | 세션 ID |
| job, persona, mode | string | 선택한 값 |
| questions | array | `{ id: string, competency_id: string, text: string }`. 질문 수는 5개 [확정: 10.26] |

정상 예시 (가상 데이터). `session_id`와 질문 `id`는 DB의 UUID 문자열이다 (F2-1). 질문은 직무 루브릭의 역량 5개에 하나씩, `questions.position` 1~5 순서로 돌려준다:
```json
{ "session_id": "6f1c2a4e-0b7d-4c1e-9a53-2d8e7f10c3b1", "job": "ai_engineer", "persona": "friendly", "mode": "practice",
  "questions": [ { "id": "0c9e5d12-7a3b-4f60-8e21-5b4d9c7a1f02", "competency_id": "problem_solving", "text": "'문제 정의·원인 분석' 역량을 보여 준 경험을 구체적으로 말씀해 주세요." } ] }
```

| 오류 | code |
|---|---|
| 400 | INVALID_FILE (PDF가 아님. 확장자가 아니라 파일 앞부분 `%PDF-`로 판정), JOB_POSTING_REQUIRED (공백만 있는 공고 텍스트도 없는 것으로 봄), INVALID_REQUEST |
| 401 | UNAUTHORIZED |
| 422 | NO_TEXT_EXTRACTED |
| 502 | JOB_POSTING_FAILED (원티드 조회 실패, 프론트는 텍스트 입력을 안내), LLM_FAILED |

### 구조화된 공고 (`job_posting`) [제안: 10.27]
F1-3 모듈 `backend/app/job_posting.py`의 `structure_posting()`이 만든다. `POST /sessions`가 세션 행을 먼저 저장한 뒤 그 `session_id`를 넘겨 부르고(구조화 로그가 세션에 연결되게), 결과 전체를 `sessions.posting_structured`에, `source`를 `sessions.posting_source`에 저장한다 (F2-1). 원티드 조회가 실패해 텍스트로 이어 간 경우 `source`는 `text`다. 구조화나 질문 저장이 실패하면 만든 세션 행을 지우고 오류를 돌려준다. 사용자 기능인 세션 삭제(6번)와 다른 내부 롤백이며, 이때 실패한 노드의 로그는 `session_id`가 null이 된다 [제안: 10.27]. 원티드 본문을 가공한 결과도 저장한다 [제안: 10.27, 박은영 결정, 이소정 확인 전. 원티드 약관 확인 전, PRD 9번]. 원문(원티드 응답, 붙여넣은 텍스트)은 저장하지 않는다. F1-4 질문 생성에 넘기는 연결은 아직이다. 원티드 경로와 붙여넣기 경로의 키가 같다.

- `job_posting_id`는 공고 ID 숫자 또는 `https://www.wanted.co.kr/wd/<ID>` URL(쿼리·해시 무시)을 받는다. 원티드 조회가 실패했을 때 `job_posting_text`가 있으면 텍스트로 이어 가고, 없으면 502 `JOB_POSTING_FAILED`다. 원티드가 아닌 URL도 `JOB_POSTING_FAILED`다
- 공고 텍스트는 20,000자까지 받는다. 넘으면 400 `INVALID_REQUEST`다

| 필드 | 자료형 | 설명 |
|---|---|---|
| source | string | `wanted` 또는 `text` |
| posting_id | string \| null | 원티드 공고 ID. 텍스트 경로는 null |
| position, company | string \| null | 포지션명, 회사명. 원티드 경로는 API 값(`detail.name`, `company.name`) |
| main_tasks, requirements, preferred | string[] | 주요업무, 자격요건, 우대사항 항목. 신입·경력 구분이 있는 공고는 항목 앞에 `[신입] `, `[경력] ` |
| keywords | string[] | 기술·도구·도메인 용어 (LLM 추출, 최대 15개 요청) |
| annual_from, annual_to | integer \| null | 요구 경력 연수. 원티드 경로는 API 값이고 `annual_to=100`(n년 이상)은 null로 바꾼다. 텍스트 경로는 LLM이 본문에서 읽는다 |

## 2. 질문 음성(TTS)
관련 요구사항: REQ-05 · 관련 기능: F2

`GET /sessions/{session_id}/questions/{question_id}/audio`

응답 `200`: 오디오 본문 `audio/mpeg` [제안: 10.26]. TTS `tts-1`의 기본 출력이 mp3이고 모든 브라우저가 재생한다
오류: 404 NOT_FOUND, 502 TTS_FAILED

## 3. 답변 업로드와 분석
관련 요구사항: REQ-02, REQ-03, REQ-04, REQ-09 · 관련 기능: F2, F3, F4

`POST /sessions/{session_id}/answers` (multipart/form-data)

| 필드 | 자료형 | 필수 | 설명 |
|---|---|---|---|
| question_id | string | 필수 | 답하는 질문 ID |
| audio | file | 필수 | 녹음 파일 `audio/webm` [제안: 10.26]. 크롬 MediaRecorder 기본 포맷이라 변환 없이 올리고, STT `whisper-1`이 webm을 받는다 (PoC `model-labs/realtime-poc`에서 같은 경로로 동작) |

평가 결과는 사용자, 직무, 세션, 모드, 질문, 역량 ID, 시도 번호, 루브릭 버전, 시도 시각을 키로 저장한다 [확정: 10.26] (PRD 9번). 같은 질문에 다시 답하면(연습 모드의 "다시 말하기") 새 시도로 저장한다. 다시 말하기는 5번까지다 [확정: 10.26]. 질문당 첫 답변을 포함한 전체 시도가 5번이다(`attempt_no` 1~5, 10.26 회의록). 한도를 넘으면 409 `ATTEMPT_LIMIT_EXCEEDED` [제안: 10.26]. 답변 종료 조건은 사용자 종료 버튼, 답변 시간 2분 이내, 무음 10초다 [확정: 10.26] (PRD 3번).

응답 `200`

| 필드 | 자료형 | 설명 |
|---|---|---|
| answer_id | string | |
| attempt | number | 같은 질문의 몇 번째 시도인지 (1부터) |
| rubric_version | string | 평가에 쓴 루브릭 버전 [확정: 10.26] |
| attempted_at | string | 시도 시각 (ISO 8601) [확정: 10.26] |
| transcript.text | string | 전사 텍스트 |
| transcript.words | array | `{ word: string, start: number, end: number }` (초 단위) |
| metrics.speech_rate_wpm | number \| null | 말 속도. 단어가 없거나 길이가 0이면 null |
| metrics.pauses | object | `{ count: number, total_sec: number, max_sec: number }` |
| metrics.filler_words | object | `{ count: number, items: { [word: string]: number } }` |
| metrics.volume | object \| null | 음량. 답변 자체의 중간 크기 대비 dB `{ segments_db: number[5], std_db: number, trend_db: number }` [제안: 10.27] (ARCHITECTURE 음성 지표 계산 규칙) |
| metrics.tone | object \| null | 억양 일관성 `{ f0_median_hz: number, f0_std_semitone: number, flag: "high" \| null }` [제안: 10.27] |
| metrics.tremor | object \| null | 떨림 `{ jitter_pct: number, shimmer_pct: number, flag: "high" \| null }` [제안: 10.27] |
| evaluation.star | object | `{ s: boolean, t: boolean, a: boolean, r: boolean }` 요소 존재 여부 |
| evaluation.competency | object | `{ competency_id: string, score: number (1~5), evidence: string[] (근거 답변 문장), comment: string }` |
| feedback | object \| null | 연습 모드에서만 채움: `{ strengths: string[], improvements: string[], guide: string, previous_attempt: object \| null }`. 실전 모드는 null |

오류: 400 INVALID_AUDIO, 404 NOT_FOUND, 409 ATTEMPT_LIMIT_EXCEEDED, 409 SESSION_ENDED, 422 EMPTY_SPEECH, 502 STT_FAILED, 502 LLM_FAILED

F2-1 구현 [제안: 10.27]:
- 시도 한도는 연습 모드 질문당 5번, 실전 모드 질문당 1번이다 (실전 모드는 다시 말하기가 없다, PRD 3번). 넘으면 409 `ATTEMPT_LIMIT_EXCEEDED`
- 종료된 세션에 답하면 409 `SESSION_ENDED`. 다른 세션의 질문 ID면 404 `NOT_FOUND`. 빈 녹음 파일이면 400 `INVALID_AUDIO`
- 질문 순서는 서버가 강제하지 않는다. 연습 모드는 질문을 골라 답하고, 실전 모드는 화면이 `questions` 순서대로 진행한다
- `transcript`, `metrics`, `evaluation`, `feedback`은 해당 태스크가 붙기 전까지 `null`이다

## 3-1. 세션 종료 [제안: 10.27]
관련 기능: F2-1. 연습 모드의 "연습 종료"와 실전 모드의 마지막 질문 뒤에 부른다. 실전 모드 종합 리포트(4번)는 종료된 세션에만 만든다

`POST /sessions/{session_id}/end` (multipart/form-data)

| 필드 | 자료형 | 필수 | 설명 |
|---|---|---|---|
| end_reason | string | 필수 | `user_stop`(종료 버튼), `time_limit`(시간 제한), `silence`(무음). DB `sessions.end_reason`의 값 3가지 [확정: 10.26] |

응답 `200`: `{ session_id, status: "ended", end_reason, ended_at }`
오류: 400 INVALID_REQUEST, 404 NOT_FOUND, 409 SESSION_ENDED (이미 종료됨)

## 4. 종합 리포트 (실전 모드)
관련 요구사항: REQ-07, REQ-10 · 관련 기능: F5. 연습 모드의 질문 단위 리포트는 REQ-09, F4다

`GET /sessions/{session_id}/report`

| 필드 | 자료형 | 설명 |
|---|---|---|
| summary | string | 종합 해석형 피드백 |
| competency_scores | array | 역량별 `{ competency_id, score, evidence: string[] }` |
| delivery_feedback | string | 음성 지표 해석 |
| strengths, improvements | string[] | 강점, 보완점 |
| filler_word_correction | string | 습관어 교정 |
| items | array | 질문별 `{ question_id, transcript, evaluation_feedback: string, model_answer: string }` |

종합 리포트는 실전 모드 종료 후 만든다 (PRD 3번). 연습 모드는 종합 리포트 없이 질문 단위 리포트(시도 추이 + 마지막 시도 피드백)를 만든다 [확정: 10.26]. 연습 모드 리포트의 엔드포인트는 `GET /sessions/{session_id}/questions/{question_id}/report` [제안: 10.26]이고, 필드는 F4-1에서 정한다 [미정]. 내용 점수와 음성 지표는 합산하지 않고 따로 보여준다 [확정: 10.26] (PRD 8번). 세부 필드는 [미정]. 오류: 404 NOT_FOUND, 409 SESSION_NOT_FINISHED

## 5. 회차별·직무별 기록
관련 요구사항: REQ-11, REQ-12 · 관련 기능: F7

`GET /history?job={job}`

| 필드 | 자료형 | 설명 |
|---|---|---|
| sessions | array | `{ session_id, job, mode, started_at, competency_scores }` 회차순 |
| trends | object | 역량별 점수 추이, 반복되는 강점·약점 (세부 필드 [미정]) |

## 6. 세션 삭제: 두지 않음 [확정: 10.26]
기록 저장으로 원칙을 바꿔(PRD 9번) 자동 삭제는 하지 않는다. 사용자가 직접 지우는 기능(`DELETE /sessions/{session_id}`)도 두지 않는다.
