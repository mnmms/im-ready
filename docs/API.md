# API: 입출력 명세

전체가 **제안**이다. 코드가 없고 팀 합의 전이다. 구현 후 실제 구조에 맞춰 갱신하고, 명세를 바꾸면 BE·FE·AI 상대 작업에 미치는 영향을 함께 확인한다. 점수 범위, 오디오 포맷 같은 [미정] 값은 D1~W1에서 정한다.

## 공통
- 형식: JSON (파일 업로드는 `multipart/form-data`)
- 오류 응답:
```json
{ "error": { "code": "NO_TEXT_EXTRACTED", "message": "이력서에서 텍스트를 추출하지 못했습니다." } }
```

## 1. 세션 생성 + 질문 생성
관련 요구사항: REQ-01, REQ-06 · 관련 작업: W1-1, W1-2, W1-3

`POST /sessions` (multipart/form-data)

| 필드 | 자료형 | 필수 | 설명 |
|---|---|---|---|
| resume | file (PDF) | 필수 | 텍스트 PDF |
| persona | string | 필수 | `angel` 또는 `fierce` |

응답 `201`

| 필드 | 자료형 | 설명 |
|---|---|---|
| session_id | string | 세션 ID |
| persona | string | 선택한 페르소나 |
| questions | array | `{ id: string, text: string, kind: "main" }` 5개 내외 |

정상 예시 (가상 데이터):
```json
{ "session_id": "s_001", "persona": "angel",
  "questions": [ { "id": "q1", "text": "가상 프로젝트에서 맡은 역할을 설명해 주세요.", "kind": "main" } ] }
```

| 오류 | code |
|---|---|
| 400 | INVALID_FILE (PDF가 아님) |
| 422 | NO_TEXT_EXTRACTED |
| 502 | LLM_FAILED |

## 2. 질문 음성(TTS)
관련 요구사항: REQ-05 · 관련 작업: W1-6

`GET /sessions/{session_id}/questions/{question_id}/audio`

응답 `200`: 오디오 본문 (포맷 [미정], 예: `audio/mpeg`)
오류: 404 NOT_FOUND, 502 TTS_FAILED

## 3. 답변 업로드와 분석
관련 요구사항: REQ-02, REQ-03, REQ-04 · 관련 작업: W1-4, W1-5, W2-1, W2-2

`POST /sessions/{session_id}/answers` (multipart/form-data)

| 필드 | 자료형 | 필수 | 설명 |
|---|---|---|---|
| question_id | string | 필수 | 답하는 질문 ID |
| audio | file | 필수 | 녹음 파일 (포맷 [미정]) |

응답 `200`

| 필드 | 자료형 | 설명 |
|---|---|---|
| answer_id | string | |
| transcript.text | string | 전사 텍스트 |
| transcript.words | array | `{ word: string, start: number, end: number }` (초 단위) |
| metrics.speech_rate_wpm | number | 말 속도 |
| metrics.pauses | object | `{ count: number, total_sec: number, max_sec: number }` |
| metrics.filler_words | object | `{ count: number, items: { [word: string]: number } }` |
| metrics.volume | object | 음량 (세부 필드 [미정]) |
| evaluation | object | `star`, `evidence`, `relevance`, `consistency` 각각 `{ score: number, comment: string }` (점수 범위 [미정]) |
| follow_up | object \| null | 꼬리질문 `{ id, text, kind: "follow_up" }`, 없으면 null |

오류: 400 INVALID_AUDIO, 404 NOT_FOUND, 422 EMPTY_SPEECH, 502 STT_FAILED, 502 LLM_FAILED

## 4. 종합 리포트
관련 요구사항: REQ-07 · 관련 작업: W2-4, W2-5

`GET /sessions/{session_id}/report`

| 필드 | 자료형 | 설명 |
|---|---|---|
| summary | string | 종합 해석형 피드백 |
| items | array | 질문별 `{ question_id, transcript, metrics_feedback: string, evaluation_feedback: string }` |

세부 필드는 [미정]. 오류: 404 NOT_FOUND

## 5. 세션 삭제
개인정보 원칙(이력서·음성 삭제)과 연결

`DELETE /sessions/{session_id}` → `204`. 이력서와 음성 파일을 삭제한다. 세션 종료 후 자동 삭제(TTL)와의 관계는 [미정].
