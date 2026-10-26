# API: 입출력 명세

전체가 **제안**이다. 코드가 없고 팀 합의 전이다. 구현 후 실제 구조에 맞춰 갱신하고, 명세를 바꾸면 BE·FE·LLM·음성AI 상대 작업에 미치는 영향을 함께 확인한다. 오디오 포맷 같은 [미정] 값은 F0-4(API 스키마 합의)에서 정한다.

## 공통
- 형식: JSON (파일 업로드는 `multipart/form-data`)
- 실시간 통신: 실시간 전사 표시는 하지 않고, 실시간 통신이 필요한 곳에는 WebSocket을 쓴다 [확정: 10.26]. 엔드포인트와 메시지 형식은 F0-4에서 정한다 [미정]
- 인증: 모든 요청 헤더에 토큰을 담는다 (`Authorization: Bearer <token>`) [제안]
  - **F7 전까지 (임시)** [확정: 10.21]: 로그인된 것으로 가정한다. 브라우저 localStorage에 임의 값을 저장해 토큰으로 쓴다 [확정: 10.22] (F0-4)
  - **F7 이후**: 실제 로그인으로 받은 토큰으로 바꾸고 임시 토큰은 없앤다. 방식은 Supabase Auth [제안] (PRD REQ-11)
- 오류 응답:
```json
{ "error": { "code": "NO_TEXT_EXTRACTED", "message": "이력서에서 텍스트를 추출하지 못했습니다." } }
```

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

정상 예시 (가상 데이터):
```json
{ "session_id": "s_001", "job": "ai_engineer", "persona": "friendly", "mode": "practice",
  "questions": [ { "id": "q1", "competency_id": "problem_solving", "text": "가상 프로젝트에서 장애 원인을 찾아 해결했던 경험을 말씀해 주세요." } ] }
```

| 오류 | code |
|---|---|
| 400 | INVALID_FILE (PDF가 아님), JOB_POSTING_REQUIRED |
| 422 | NO_TEXT_EXTRACTED |
| 502 | JOB_POSTING_FAILED (원티드 조회 실패, 프론트는 텍스트 입력을 안내), LLM_FAILED |

## 2. 질문 음성(TTS)
관련 요구사항: REQ-05 · 관련 기능: F2

`GET /sessions/{session_id}/questions/{question_id}/audio`

응답 `200`: 오디오 본문 (포맷 [미정], 예: `audio/mpeg`)
오류: 404 NOT_FOUND, 502 TTS_FAILED

## 3. 답변 업로드와 분석
관련 요구사항: REQ-02, REQ-03, REQ-04, REQ-09 · 관련 기능: F2, F3, F4

`POST /sessions/{session_id}/answers` (multipart/form-data)

| 필드 | 자료형 | 필수 | 설명 |
|---|---|---|---|
| question_id | string | 필수 | 답하는 질문 ID |
| audio | file | 필수 | 녹음 파일 (포맷 [미정]) |

평가 결과는 사용자, 직무, 세션, 모드, 질문, 역량 ID, 시도 번호, 루브릭 버전, 시도 시각을 키로 저장한다 [확정: 10.26] (PRD 9번). 같은 질문에 다시 답하면(연습 모드의 "다시 말하기") 새 시도로 저장한다. 다시 말하기는 5번까지다 [확정: 10.26]. 한도를 넘었을 때의 오류 코드는 [미정]이다. 답변 종료 조건은 사용자 종료 버튼, 답변 시간 2분 이내, 무음 10초다 [확정: 10.26] (PRD 3번).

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

오류: 400 INVALID_AUDIO, 404 NOT_FOUND, 422 EMPTY_SPEECH, 502 STT_FAILED, 502 LLM_FAILED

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

종합 리포트는 실전 모드 종료 후 만든다 (PRD 3번). 연습 모드는 종합 리포트 없이 질문 단위 리포트(시도 추이 + 마지막 시도 피드백)를 만든다 [확정: 10.26]. 연습 모드 리포트의 엔드포인트와 필드는 [미정]이다 (F0-4). 내용 점수와 음성 지표는 합산하지 않고 따로 보여준다 [확정: 10.26] (PRD 8번). 세부 필드는 [미정]. 오류: 404 NOT_FOUND, 409 SESSION_NOT_FINISHED

## 5. 회차별·직무별 기록
관련 요구사항: REQ-11, REQ-12 · 관련 기능: F7

`GET /history?job={job}`

| 필드 | 자료형 | 설명 |
|---|---|---|
| sessions | array | `{ session_id, job, mode, created_at, competency_scores }` 회차순 |
| trends | object | 역량별 점수 추이, 반복되는 강점·약점 (세부 필드 [미정]) |

## 6. 세션 삭제: 두지 않음 [확정: 10.26]
기록 저장으로 원칙을 바꿔(PRD 9번) 자동 삭제는 하지 않는다. 사용자가 직접 지우는 기능(`DELETE /sessions/{session_id}`)도 두지 않는다.
