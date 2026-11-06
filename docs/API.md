# API: 입출력 명세

전체가 **제안**이다. 팀 합의 전이다. 구현 후 실제 구조에 맞춰 갱신하고, 명세를 바꾸면 BE·FE·LLM·음성AI 상대 작업에 미치는 영향을 함께 확인한다. F0-4에서 정하기로 한 [미정] 값은 **[제안: 10.26]**으로 채웠고, 상대 담당자가 확인하면 [확정]으로 바꾼다.

구현 상태 (F2-1, 26.10.28): `backend/app/sessions.py`에 `POST /sessions`, `POST /sessions/{session_id}/answers`, `POST /sessions/{session_id}/end`가 있고 Supabase에 저장한다. 질문 음성 `GET /sessions/{session_id}/questions/{question_id}/audio`(2번, F2-2)는 저장된 질문을 읽어 음성을 만든다. F7 전에는 모든 요청을 개발용 사용자 1번(`backend/db/seeds/dev_user.sql`)으로 저장한다. 세션 생성 때 확인된 이력서 텍스트(`resume_text`)와 공고를 함께 구조화(F1-2, F1-3)해 `sessions.resume_structured`, `sessions.posting_structured`에 저장하고, 그 결과로 질문 5개를 만들고 선택한 페르소나 말투로 바꾼다(F1-4, F6-1). 답변은 시도 번호만 매겨 저장하고, 전사·지표·평가·피드백은 F2-4·F3-3·F3-4·F4-1에서 채운다.

## 공통
- 형식: JSON (파일 업로드는 `multipart/form-data`)
- 실시간 통신: 실시간 전사 표시는 하지 않고, 실시간 통신이 필요한 곳에는 WebSocket을 쓴다 [확정: 10.26]. F4-1(연습 모드 피드백)은 WebSocket을 쓰지 않고 `POST /sessions/{session_id}/answers`의 HTTP 응답으로 피드백을 돌려준다 [제안: 10.30]. 실측 응답이 STT 포함 9.3~15.6초라 HTTP로 충분하다고 봤고, 글자 단위로 보내면 코드 검사(인용, 이미 있는 내용 거르기) 전의 문장이 화면에 나가기 때문이다 ([model-labs/practice-feedback](../model-labs/practice-feedback/README.md) 결과 5번). F4-2 화면에서 대기가 문제로 확인되면 코드 검사를 통과한 항목만 보내는 항목 단위 전송을 별도 작업으로 검토한다. 엔드포인트와 메시지 형식은 그때 정한다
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
  - 503 `DB_UNAVAILABLE` [제안: 10.28]: 저장소(Supabase) 연결 실패, 시간 초과, 요청 중 연결 끊김. 연결 단계 오류는 서버가 1회 재시도한 뒤에도 실패한 경우다. 처리되지 않은 500은 CORS 헤더가 없어 화면이 내용을 읽지 못하므로 이 형식으로 돌려준다. 응답 대기 중 시간 초과나 끊김이면 저장이 이미 됐을 수도 있다. 그래서 화면은 세션 종료를 다시 보내 409 `SESSION_ENDED`를 받으면 종료된 것으로 본다 [제안: 10.30, F4-2]

## 1. 세션 생성 + 질문 생성
관련 요구사항: REQ-01, REQ-06, REQ-08 · 관련 기능: F0, F1(질문 생성), F2(세션 관리), F6

`POST /sessions` (multipart/form-data)

| 필드 | 자료형 | 필수 | 설명 |
|---|---|---|---|
| resume_text | string | 필수 | 사용자가 확인한 이력서 텍스트 (20~20,000자) [제안: 10.27]. `POST /resumes/redact`(7번)가 PDF에서 뽑아 개인정보를 지운 텍스트를 사용자가 확인·수정한 것이다. 예전에는 PDF 파일(`resume`)을 받았다 |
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
  "questions": [ { "id": "0c9e5d12-7a3b-4f60-8e21-5b4d9c7a1f02", "competency_id": "problem_solving", "text": "지원자님이 가상회사에서 RAG 기반 사내 검색을 만들 때 검색 품질 문제를 어떻게 정의하고 원인을 찾으셨는지 말씀해 주세요." } ] }
```

| 오류 | code |
|---|---|
| 400 | JOB_POSTING_REQUIRED (공백만 있는 공고 텍스트도 없는 것으로 봄), INVALID_REQUEST (`resume_text`가 없거나 20자 미만, 20,000자 초과 포함) |
| 401 | UNAUTHORIZED |
| 422 | (없음. 스캔 PDF의 `NO_TEXT_EXTRACTED`는 PDF를 받는 `POST /resumes/redact`가 낸다) |
| 502 | JOB_POSTING_FAILED (원티드 조회 실패, 프론트는 텍스트 입력을 안내), LLM_FAILED |

### 구조화된 공고 (`job_posting`) [제안: 10.27]
F1-3 모듈 `backend/app/job_posting.py`의 `structure_posting()`이 만든다. `POST /sessions`가 세션 행을 먼저 저장한 뒤 그 `session_id`를 넘겨 부르고(구조화 로그가 세션에 연결되게), 결과 전체를 `sessions.posting_structured`에, `source`를 `sessions.posting_source`에 저장한다 (F2-1). 원티드 조회가 실패해 텍스트로 이어 간 경우 `source`는 `text`다. 이력서·공고 구조화, 질문 생성, 질문 저장 중 하나가 실패하면 만든 세션 행을 지우고 오류를 돌려준다. 사용자 기능인 세션 삭제(6번)와 다른 내부 롤백이며, 이때 실패한 노드의 로그는 `session_id`가 null이 된다 [제안: 10.27]. 원티드 본문을 가공한 결과도 저장한다 [제안: 10.27, 박은영 결정, 이소정 확인 전. 원티드에 프로젝트 용도로 확인받고 키를 발급받은 것을 이용 허락으로 봄(10.28), PRD 10번]. 원문(원티드 응답, 붙여넣은 텍스트)은 저장하지 않는다. 구조화 결과는 F1-4 질문 생성에 넘긴다. 원티드 경로와 붙여넣기 경로의 키가 같다.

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
F1-4 모듈 `backend/app/question_generation.py`의 `generate_questions(job, resume, posting)`이 만든다. 입력은 구조화된 이력서(7-2 `resume`)와 구조화된 공고(위 `job_posting`)다. `POST /sessions`가 이력서·공고 구조화 뒤에 부른다. 질문은 `competency_id`, `text`만 `questions`에 저장하고 `resume_basis`, `posting_basis`는 저장하지 않는다 (컬럼 없음).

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

구현 (F2-2): `backend/app/tts.py`의 `synthesize`가 `tts-1`(`alloy`)로 mp3를 만든다. 음성은 저장하지 않고 요청 때마다 만든다. 그 세션에 저장된 질문(`questions`)을 읽고, 세션이나 질문이 없거나 다른 세션의 질문이면 404다. 종료된 세션의 질문도 읽는다. 호출은 `run_logs`에 그 세션 ID로 남는다. 502를 받으면 프론트는 질문을 텍스트로만 보여준다 (PRD 5번 TTS 실패)

## 3. 답변 업로드와 분석
관련 요구사항: REQ-02, REQ-03, REQ-04, REQ-09 · 관련 기능: F2, F3, F4

`POST /sessions/{session_id}/answers` (multipart/form-data)

| 필드 | 자료형 | 필수 | 설명 |
|---|---|---|---|
| question_id | string | 필수 | 답하는 질문 ID |
| audio | file | 필수 | 녹음 파일 `audio/webm` [제안: 10.26]. 크롬 MediaRecorder 기본 포맷이라 변환 없이 올리고, STT `whisper-1`이 webm을 받는다 (PoC `model-labs/practice-latency-poc`에서 같은 경로로 동작) |
| vision | string (JSON) | 선택 | 브라우저에서 계산한 답변 하나의 영상 관찰 요약 [제안: 10.28] (PRD 6번). 형식은 아래 "vision 형식". 웹캠을 끄거나 거부하면 보내지 않는다. 답변 도중 카메라가 끊기거나 탭이 숨겨진 답변도 보내지 않는다 [제안: 10.29] (PRD 6번). 서버는 `attempts.vision`에 그대로 저장하고 응답 `vision`으로 돌려준다 |

vision 형식 [제안: 10.29, F10-1] (근거 [vision-baseline](../model-labs/vision-baseline/README.md) 3·6번):

```json
{"gaze": {"front_ratio": 0.82, "away_count": 3},
 "posture": {"shoulder_tilt_deg": 2.1, "head_tilt_deg": 1.4, "tilted_ratio": 0.12},
 "face_ratio": 0.98, "seconds": 62.3, "module": "v2"}
```

| 필드 | 자료형 | 설명 |
|---|---|---|
| gaze.front_ratio | number (0~1) | 답변 중 정면으로 판정된 프레임 비율 |
| gaze.away_count | number | 1.5초 이상 이어진 시선 이탈 횟수 |
| posture | object \| null | 어깨가 안 보이면 null |
| posture.shoulder_tilt_deg | number | 어깨선 기울기 절댓값의 중앙값(도). 2.5° 넘으면 기울었다고 본다 (v1은 3°) |
| posture.head_tilt_deg | number \| null | v2. 머리 기울기: 머리가 한쪽 어깨 쪽으로 기운 각도(화면 수평 0° 기준, 0~180), 중앙값(도). 기록용이고 안내에는 쓰지 않는다(옆을 볼 때도 커짐). 얼굴이 안 보였으면 null |
| posture.tilted_ratio | number (0~1) | v2. 어깨가 보인 프레임 중 자세가 기운 프레임 비율(어깨선 3° 초과 또는 머리 기울기 8° 초과). 0.55 넘으면 안내한다 |
| face_ratio | number (0~1) | 얼굴이 감지된 프레임 비율. 낮으면 위 값을 믿기 어렵다 |
| seconds | number | 관찰한 답변 길이(초) |
| module | string | 계산 방식 버전. 기준값이 바뀌면 올린다. 현재 `v2` [제안: 10.30]. 버전별 차이는 [vision-baseline](../model-labs/vision-baseline/README.md) 7번 |

- 이탈 판정: 면접 전 "정면 맞추기"에서 잡은 개인 기준 대비 고개 위아래 10° 또는 눈동자 점수 +0.2를 넘으면 이탈이다 (고개 좌우 40°는 사실상 쓰이지 않음, 깜빡임 프레임은 눈 판정 제외). 기준값은 녹화 4개로 정한 [제안]이다
- 점수가 아니다. BARS 점수와 합치지 않는다 (PRD 6번)
- 서버 검사 [제안: 10.30, F10-3]: 위 필드와 범위(비율 0~1, 어깨 기울기 0~90°, 머리 기울기 0~180°, 길이 0~600초, `module`은 `v<번호>`)만 받는다. v2 필드(`head_tilt_deg`, `tilted_ratio`)는 선택이라 v1 형식도 받는다. 다른 필드(프레임별 값 등)가 있거나 형식이 틀리면 STT 전에 400 `INVALID_REQUEST`. 받은 값은 `attempts.vision`에 그대로 저장하고 응답 `vision`으로 돌려준다 (`backend/app/vision.py`)
- 상체 흔들림 `sway`는 10.29에 뺐다 (PRD 6번)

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
| vision | object \| null | 요청의 `vision`을 그대로 돌려준다. 보내지 않았으면 null [제안: 10.28] |
| feedback | object \| null | 연습 모드에서만 채움: `{ strengths: string[], improvements: string[], guide: string, previous_attempt: object \| null }`. 실전 모드는 null. `previous_attempt`는 같은 질문의 직전 시도 `{ attempt, score, star, speech_rate_wpm, filler_count, summary }` [제안: 10.30, F4-1]. 수치는 저장된 시도에서 읽는다. `summary`의 점수 변화와 STAR 변화 문장은 코드가 쓰고, 이전 가이드를 반영했는지만 LLM이 쓴다. 첫 시도는 null |

오류: 400 INVALID_AUDIO, 400 INVALID_REQUEST (`vision` 형식), 404 NOT_FOUND, 409 ATTEMPT_LIMIT_EXCEEDED, 409 SESSION_ENDED, 422 EMPTY_SPEECH, 502 STT_FAILED, 502 LLM_FAILED

F2-1 구현 [제안: 10.27]:
- 시도 한도는 연습 모드 질문당 5번, 실전 모드 질문당 1번이다 (실전 모드는 다시 말하기가 없다, PRD 3번). 넘으면 409 `ATTEMPT_LIMIT_EXCEEDED`. 같은 질문에 업로드가 동시에 와서 같은 시도 번호를 차지하려 해도(DB unique 위반) 같은 409다. 다른 DB 오류는 500이다
- [제안: 10.28, 이소정] 응답에 이 질문에 남은 시도 수 `attempts_left`를 넣으면 화면이 모드별 한도를 몰라도 된다. 409를 받았을 때의 안내 문구와 함께 연습 모드 화면(F4-2) 때 정한다
  - [제안: 10.30, F4-2] 넣지 않는다. 남은 횟수를 보여 주는 화면은 연습 모드뿐이라 화면의 상수 5와 응답의 `attempt`로 계산한다. 5번을 채운 질문은 화면이 "시작하기"를 막고 질문 리포트로 안내하며, 그래도 409를 받으면 서버 메시지를 보여 주고 "다시 녹음"만 남긴다. 4xx 뒤에는 같은 녹음을 다시 보내도 같은 결과라 "다시 올리기"를 보이지 않는다
- 종료된 세션에 답하면 409 `SESSION_ENDED`. 다른 세션의 질문 ID면 404 `NOT_FOUND`. 빈 녹음 파일이면 400 `INVALID_AUDIO`
- 질문 순서는 서버가 강제하지 않는다. 연습 모드는 질문을 골라 답하고, 실전 모드는 화면이 `questions` 순서대로 진행한다
- STT(F2-4)·음성 지표(F3-3)·BARS 평가(F3-4)는 F2-5에서 이 API에 연결했다 [제안: 10.29]. 순서는 시도 한도 검사 → STT → 음성 지표 → 평가 → 시도 저장이고, 어느 단계가 실패하면 시도를 저장하지 않아 시도 횟수를 쓰지 않는다. 한도 검사가 STT·LLM 호출보다 먼저라 한도를 넘긴 요청은 비용이 들지 않는다. `transcript`, `metrics`, `evaluation`은 응답에 채워지고 `attempts`에 저장된다(`transcript_text`, `transcript_words`, `metrics`, `evaluation`, `score`, `weakness_tags`, `stt_model`, `metrics_module`, `llm_model`, `prompt_version`). `feedback`은 F4-1, `vision`은 F10-3 전까지 `null`이다 (10.28, 박은영 제안·이소정 동의)
- [제안: 10.28, 박은영] 실전 모드에서 409 `ATTEMPT_LIMIT_EXCEEDED`를 받으면 화면은 안내 없이 다음 질문으로 넘어간다. 다음 질문 음성(2번)은 앞 답변 중에 미리 받아 둔다 (F2-3, 지연 근거는 F2-2 `model-labs/tts-latency`)

## 3-1. 세션 종료 [제안: 10.27]
관련 기능: F2-1. 연습 모드의 "연습 종료"와 실전 모드의 마지막 질문 뒤에 부른다. 실전 모드 종합 리포트(4번)는 종료된 세션에만 만든다

`POST /sessions/{session_id}/end` (multipart/form-data)

| 필드 | 자료형 | 필수 | 설명 |
|---|---|---|---|
| end_reason | string | 필수 | `user_stop`(종료 버튼), `time_limit`(시간 제한), `silence`(무음). DB `sessions.end_reason`의 값 3가지 [확정: 10.26] |

응답 `200`: `{ session_id, status: "ended", end_reason, ended_at }`
오류: 400 INVALID_REQUEST, 404 NOT_FOUND, 409 SESSION_ENDED (이미 종료됨)

연습 마침 화면의 질문별 답함·건너뜀, 시도 수, 첫·마지막 점수는 이 응답에 없고 화면이 답변 응답(3번)을 모아 만든다 [제안: 10.30, F4-2]. 메모리에만 두므로 새로고침하면 사라진다

`evaluation`을 만드는 모듈 [제안: 10.28] (F3-4): `backend/app/evaluation.py`의 `evaluate_answer(job, competency_id, question, transcript)`. 엔드포인트 연결은 답변 저장 쪽에서 붙인다.
- 질문의 역량 하나만 채점한다 (위 `evaluation.competency`가 객체 하나. PRD 10번 "A안"은 [미정]). 그 역량의 정의·행동지표·반증지표·앵커와 직무의 채점 규칙을 `backend/app/rubric/`에서 읽는다
- LLM 호출 1회, strict JSON. 출력 순서는 STAR → 근거 → comment → score (읽고 앵커와 비교한 뒤 점수)
- 코드 검사: STAR 구절과 `evidence`는 답변 전사에 실제로 있는 것만 남긴다(띄어쓰기·문장부호 차이는 허용). 행동 구절의 주어가 다른 사람("저희 팀이", "팀장님이")이면 본인 행동이 아니다. 본인 행동과 결과가 함께 없으면 3점 이상을 2점으로 낮추고 comment에 그 이유를 덧붙인다 (루브릭 채점 규칙)
- 반환에 `rubric_version`, `prompt_version`, `llm_model`을 같이 돌려준다 (`attempts` 저장 열). 페르소나는 받지 않는다 (F6 검수 기준)
- `run_logs`에는 `answer_evaluation` 노드로 점수, STAR, 근거 수, 답변에 없어 버린 구절 수만 남기고 답변 원문은 남기지 않는다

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

종합 리포트는 실전 모드 종료 후 만든다 (PRD 3번). 연습 모드는 종합 리포트 없이 질문 단위 리포트(시도 추이 + 마지막 시도 피드백)를 만든다 [확정: 10.26]. 연습 모드 리포트는 4-1번이다. 내용 점수와 음성 지표는 합산하지 않고 따로 보여준다 [확정: 10.26] (PRD 8번). 종합 리포트의 세부 필드는 [미정]. 오류: 404 NOT_FOUND, 409 SESSION_NOT_FINISHED

## 4-1. 질문 단위 리포트 (연습 모드) [제안: 10.30, F4-1]
관련 요구사항: REQ-09 · 관련 기능: F4. 답변별 피드백(3번 `feedback`)이 다음 시도를 위한 팁이라면, 질문 단위 리포트는 한 질문의 모든 시도를 모아 남은 약점을 보완하게 한다

`GET /sessions/{session_id}/questions/{question_id}/report` [제안: 10.26]

| 필드 | 자료형 | 설명 |
|---|---|---|
| question_id | string | |
| attempts_count | number | 리포트에 들어간 시도 수 |
| trend | array | 시도마다 `{ attempt, attempted_at, score, star, speech_rate_wpm, filler_count, pause_total_sec }`, 오래된 순. 내용 점수와 음성 지표를 나란히 두고 합치지 않는다 |
| weaknesses | object | `{ resolved: string[], remaining: string[] }`. 첫 시도에 없다가 마지막 시도에 들어간 STAR 요소, 마지막 시도에도 없는 STAR 요소 (코드로 계산) |
| summary | string | 시도를 거치며 달라진 점 1~2문장 (LLM) |
| practice | array | 남은 약점마다 `{ point, keep, add }` 최대 2개 (LLM). 남은 약점이 없으면 더 짧고 분명하게 말하는 연습 하나. `keep`은 마지막 답변 전사의 문장, `add`는 덧붙일 말의 틀로 지원자가 채울 자리를 `[수치]`처럼 빈칸으로 남긴다. `keep`이 전사에 없거나, `add`에 빈칸이 없거나, 빈칸 밖에 답변에 없는 숫자가 있으면 코드에서 버린다 |
| last_feedback | object \| null | 마지막 시도의 `feedback` (3번) |

- 세션이 진행 중이어도, 종료된 뒤에도 만든다. 처음 요청할 때 만들어 `reports`(`type = question`)에 저장하고 이후에는 DB에서 읽는다 [확정: 10.26]. 그 뒤 시도가 늘면 다시 만들어 같은 행을 고친다
- 페르소나 말투는 넣지 않는다 (답변별 피드백만 말투를 바꾼다)
- 오류: 404 NOT_FOUND (세션·질문이 없거나 다른 세션의 질문, 또는 실전 모드 질문), 409 NO_ATTEMPTS (아직 답한 기록 없음), 502 LLM_FAILED
- 구현: `backend/app/question_report.py`의 `build_report`, 프롬프트 `backend/app/prompts/question_report.txt`. `run_logs`에 `question_report` 노드로 시도 수, 항목 수, 버린 항목 수만 남기고 답변 원문은 남기지 않는다

## 5. 회차별·직무별 기록
관련 요구사항: REQ-11, REQ-12 · 관련 기능: F7

`GET /history?job={job}`

| 필드 | 자료형 | 설명 |
|---|---|---|
| sessions | array | `{ session_id, job, mode, started_at, competency_scores }` 회차순 |
| trends | object | 역량별 점수 추이, 반복되는 강점·약점 (세부 필드 [미정]) |

## 6. 세션 삭제: 두지 않음 [확정: 10.26]
기록 저장으로 원칙을 바꿔(PRD 9번) 자동 삭제는 하지 않는다. 사용자가 직접 지우는 기능(`DELETE /sessions/{session_id}`)도 두지 않는다.

## 7. 이력서: 개인정보 확인 후 분석 [제안: 10.27]
관련 요구사항: REQ-01 · 관련 기능: F1-2

이력서는 두 단계로 처리한다. 먼저 개인정보를 지운 텍스트를 사용자에게 보여 주고, 사용자가 확인한 텍스트만 LLM으로 보낸다. 규칙 기반이라 놓친 개인정보가 있을 수 있어 사용자가 확인하게 한다.

### 7-1. 개인정보 지우기 (AI 호출 없음)
`POST /resumes/redact` (multipart/form-data)

| 필드 | 자료형 | 필수 | 설명 |
|---|---|---|---|
| file | file (PDF) | 필수 | 텍스트가 있는 PDF |

응답 `200`

| 필드 | 자료형 | 설명 |
|---|---|---|
| text | string | 개인정보를 `[이메일]`, `[전화번호]`, `[링크]`, `[주민번호]`, `[생년월일]`, `[나이]`, `[주소]`로 바꾼 이력서 텍스트. 주소는 "주소:", "거주지:"처럼 콜론이 붙은 표기와 시·도부터 쓴 도로명 주소만 지운다 ("IP 주소 검증" 같은 경력 문장은 두고). 이름은 형식이 제각각이라 지우지 않는다. 화면에서 사용자가 확인·수정한다 |
| removed | array | 지운 항목 `{ type: string, value: string }`. `value`는 원래 값이라 사용자에게만 보여 주고 LLM이나 로그로 보내지 않는다 |
| truncated | boolean | 20,000자를 넘어 잘랐으면 `true`. 7-2와 `POST /sessions`가 받는 길이 상한에 맞춘 것이라, 화면은 이때 "이력서가 길어 뒷부분은 잘렸습니다"를 안내한다 |

오류: 400 INVALID_FILE, 401 UNAUTHORIZED, 422 NO_TEXT_EXTRACTED

### 7-2. 확인한 텍스트 분석
`POST /resumes/structure` (JSON)

| 필드 | 자료형 | 필수 | 설명 |
|---|---|---|---|
| text | string | 필수 | 사용자가 확인한 텍스트 (20~20,000자). 서버가 LLM으로 보내기 전에 한 번 더 개인정보를 지운다 |

응답 `200`

| 필드 | 자료형 | 설명 |
|---|---|---|
| prompt_version | string | 구조화 프롬프트 버전 (예: `v1`) |
| resume | object | 구조화된 이력서. 필드의 원본은 `backend/app/resume_parser.py`의 `RESUME_SCHEMA`: `education`, `experiences`(회사 안 과제마다 한 항목), `projects`(회사 밖 프로젝트), `skills`, `certifications`, `total_experience_months`, `summary`. 이름·연락처는 없다 |

오류: 400 INVALID_REQUEST (텍스트가 너무 짧거나 김), 401 UNAUTHORIZED, 502 LLM_FAILED

세션 생성(`POST /sessions`)은 PDF 대신 사용자가 확인한 텍스트(`resume_text`)를 받는다 [제안: 10.27] (1번). 서버는 세션을 시작할 때 이 텍스트를 한 번 더 지우고 구조화해 `sessions.resume_structured`에 저장한다. 이 텍스트는 저장하지 않는다. 구조화를 확인 직후에 미리 해 두는 방식(프론트가 구조화 결과를 시작 요청에 담는 안)은 시작 대기가 길 때 다시 검토한다 [미정].
