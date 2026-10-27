# API: 입출력 명세

전체가 **제안**이다. 팀 합의 전이다. 구현 후 실제 구조에 맞춰 갱신하고, 명세를 바꾸면 BE·FE·LLM·음성AI 상대 작업에 미치는 영향을 함께 확인한다. F0-4에서 정하기로 한 [미정] 값은 **[제안: 10.26]**으로 채웠고, 상대 담당자가 확인하면 [확정]으로 바꾼다.

구현 상태 (F0-4): `POST /sessions`만 코드가 있다. 공고 구조화(F1-3)는 모듈만 있다 ([구조화된 공고](#구조화된-공고-job_posting-제안-1027)). 인증과 입력 검증은 실제로 하고, 질문은 고정 목 데이터 5개를 돌려준다 (`backend/app/sessions.py`). 실제 질문 생성은 F1-4, 세션 저장은 F2-1에서 바꾼다.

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

정상 예시 (가상 데이터. `session_id`와 `id` 값은 F0-4 목 데이터이고, DB에 저장하면 UUID 문자열이 된다 [제안]):
```json
{ "session_id": "s_001", "job": "ai_engineer", "persona": "friendly", "mode": "practice",
  "questions": [ { "id": "q1", "competency_id": "problem_solving", "text": "가상 프로젝트에서 장애 원인을 찾아 해결했던 경험을 말씀해 주세요." } ] }
```

| 오류 | code |
|---|---|
| 400 | INVALID_FILE (PDF가 아님. 확장자가 아니라 파일 앞부분 `%PDF-`로 판정), JOB_POSTING_REQUIRED (공백만 있는 공고 텍스트도 없는 것으로 봄), INVALID_REQUEST |
| 401 | UNAUTHORIZED |
| 422 | NO_TEXT_EXTRACTED |
| 502 | JOB_POSTING_FAILED (원티드 조회 실패, 프론트는 텍스트 입력을 안내), LLM_FAILED |

### 구조화된 공고 (`job_posting`) [제안: 10.27]
F1-3 모듈 `backend/app/job_posting.py`의 `structure_posting()`이 만든다. 아직 `POST /sessions`에 연결하지 않았다 (F1-4 질문 생성, F2-1 세션 저장에서 연결). 원티드 경로와 붙여넣기 경로의 키가 같다.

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

### 질문 생성 (`questions`) [제안: 10.27]
F1-4 모듈 `backend/app/question_generation.py`의 `generate_questions(job, resume, posting)`이 만든다. 입력은 구조화된 이력서(7-2 `resume`)와 구조화된 공고(위 `job_posting`)다. 아직 `POST /sessions`에 연결하지 않았다 (세션 저장 F2-1, 이력서 입력 F1-2가 병합된 뒤 연결).

- 한 번의 LLM 호출로 직무 역량 5개(`backend/app/rubric/`)마다 질문 1개를 만든다. 순서는 루브릭 순서다
- 채용절차법 금지 항목(PRD 8번)이 질문에 들어가면 경고를 붙여 1회 다시 만들고, 그래도 있으면 502 `LLM_FAILED`다
- `run_logs`에는 `question_generation` 노드로 길이·해시·질문 수·토큰만 남기고 질문과 이력서 원문은 남기지 않는다
- 페르소나(F6-1) [제안: 10.27]: `persona`(`friendly`, `strict`)를 넘기면 위 결과의 `text`만 페르소나 말투로 바꾸는 LLM 호출이 한 번 더 있다 (`run_logs` `question_persona` 노드). 역량과 두 근거는 바뀌지 않는다. 바꾼 문장에 금지 항목 단어가 생기면 그 질문은 중립 문장을 쓴다. 친절한 관리자는 지원자를 "지원자님"이라고 부른다. 페르소나 정의의 원본은 `backend/app/persona.py`다. 답변 채점(F3-4)에는 페르소나를 넘기지 않는다 (페르소나를 바꿔도 점수는 같다, F6 검수 기준)

| 필드 | 자료형 | 설명 |
|---|---|---|
| competency_id | string | 역량 ID (루브릭) |
| text | string | 질문 문구. 1번 응답의 `questions[].text`가 된다 |
| resume_basis | string \| null | 질문에 쓴 이력서 항목 `"name: description"`. 맞는 항목이 없으면 null |
| posting_basis | string \| null | 질문에 연결한 공고 항목·키워드 원문. 없으면 null |

`resume_basis`, `posting_basis`는 질문이 왜 나왔는지 확인하고 시연에서 "공고 자격요건 → 질문" 연결을 보여 주는 용도다. 1번 응답에 넣을지, `questions` 테이블에 저장할지는 [미정]이다. 실험 결과는 [model-labs/question-generation](../model-labs/question-generation/README.md)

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
| metrics.speech_rate_wpm | number | 말 속도 |
| metrics.pauses | object | `{ count: number, total_sec: number, max_sec: number }` |
| metrics.filler_words | object | `{ count: number, items: { [word: string]: number } }` |
| metrics.volume | object | 음량 (세부 필드 [미정]) |
| metrics.tone | object | 억양 일관성 (세부 필드 [미정]) |
| metrics.tremor | object | 떨림 (세부 필드 [미정]) |
| evaluation.star | object | `{ s: boolean, t: boolean, a: boolean, r: boolean }` 요소 존재 여부 |
| evaluation.competency | object | `{ competency_id: string, score: number (1~5), evidence: string[] (근거 답변 문장), comment: string }` |
| feedback | object \| null | 연습 모드에서만 채움: `{ strengths: string[], improvements: string[], guide: string, previous_attempt: object \| null }`. 실전 모드는 null |

오류: 400 INVALID_AUDIO, 404 NOT_FOUND, 409 ATTEMPT_LIMIT_EXCEEDED, 422 EMPTY_SPEECH, 502 STT_FAILED, 502 LLM_FAILED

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
