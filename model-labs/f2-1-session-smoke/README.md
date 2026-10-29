# F2-1 세션 저장 테스트 기록 (26.10.27)

- 대상: PR #26 (`feature/F2-1-session-storage`, #27 F1-3 위에 쌓음). 세션·질문 저장, 답변 시도 저장, 세션 종료, 공고 구조화 결과 저장
- 담당: 박은영. 에이전트(Claude Code)가 실행·조회하고 박은영 PC에서 함께 확인
- 데이터: 가상 데이터만. 이력서는 `%PDF-` 헤더만 있는 가짜 파일, 녹음은 1바이트 가짜 webm, 공고는 가상 텍스트와 공개 원티드 공고 1건(394235)
- 환경: 개발용 Supabase, `gpt-4o-mini`(공고 구조화), 원티드 OpenAPI v1

## 1. 단위 테스트 (`uv run pytest`)

72개 통과 (#27의 F1-3 테스트 포함). DB는 테스트 안의 가짜 DB, 공고 구조화는 가짜 함수로 대체했다. F2-1 테스트(`backend/tests/test_sessions.py`)가 확인하는 것:

| 항목 | 기대 |
|---|---|
| 세션 생성 | 201, 질문 5개, sessions 1행·questions 5행(position 1~5), 질문 역량이 competencies 행과 같음 |
| 공고 저장 | `posting_structured`에 구조화 결과 전체, 원티드 실패 후 텍스트 대체 시 `posting_source=text`, 구조화 실패(502) 시 세션 없음 |
| 입력 검사 | 토큰 없음 401, 공고 없음 400 `JOB_POSTING_REQUIRED`, PDF 아님 400 `INVALID_FILE`(세션 없음), 허용하지 않는 값 400 `INVALID_REQUEST` |
| 답변 시도 | 같은 질문 시도 1·2번, 다른 질문은 1번부터. 저장 키가 세션·질문 값과 같음 |
| 시도 한도 | 연습 5번, 실전 1번. 넘으면 409 `ATTEMPT_LIMIT_EXCEEDED` |
| 잘못된 답변 | 다른 세션의 질문 404, 없는·형식이 틀린 세션 ID 400/404, 빈 녹음 400 `INVALID_AUDIO` |
| 세션 종료 | 200 `ended`, `ended_at` 기록, 이후 답변·재종료 409 `SESSION_ENDED`, 허용하지 않는 사유 400 |

## 2. 개발용 Supabase 스모크

다시 돌릴 때는 `uv run python backend/db/check_sessions.py` (아래 2-1, 2-2를 합친 스크립트. 2-3에서 실행함).

### 2-1. 답변 흐름 (공고 연결 전 코드)
박은영 PC에서 실행. `data_scientist`, 연습 모드, 붙여넣기 공고.

| 단계 | 기대 | 결과 |
|---|---|---|
| 세션 생성 | 201, 질문 5개 | 201, 역량 `problem_definition` 외 4개 |
| 같은 질문 답변 2회 | 200, attempt 1·2 | 200, 1·2 |
| 종료 (`user_stop`) | 200 `ended` | 200 `ended` |
| 종료 후 답변 | 409 `SESSION_ENDED` | 409 `SESSION_ENDED` |

테이블 조회 (`q.py`): sessions 1행(`status=ended`, `end_reason=user_stop`, `rubric_version=v1`, `ended_at` 있음), questions 5행, attempts 2행(사용자·직무·모드·역량·루브릭 버전이 세션과 같고 전사는 비어 있음), competencies data_scientist 5행.

### 2-2. 공고 경우별 (공고 연결 후, 원티드·LLM 실제 호출)
`ai_engineer`, 실전 모드.

| 경우 | 기대 | 결과 응답 | `posting_source` | 구조화 결과 |
|---|---|---|---|---|
| 원티드 ID 394235 | 201 `wanted` | 201 | `wanted` | posting_id 394235, 주요업무 4, 자격요건 6, 키워드 16, 질문 5 |
| 텍스트만 | 201 `text` | 201 | `text` | 주요업무 2, 자격요건 1, 키워드 5, 질문 5 |
| 없는 ID `1` + 텍스트 | 201 `text`(대체) | 201 | `text` | 텍스트와 같음, 질문 5 |
| 없는 ID `1`만 | 502, 세션 없음 | 502 `JOB_POSTING_FAILED` | - | 최근 5분 세션 3개뿐이라 세션이 만들어지지 않음 |

`run_logs`: `posting_structuring` 3건 모두 `success`. 원문 대신 길이(653자, 86자), 항목 수, 토큰(1075, 464, 472)만 남았다. competencies는 ai_engineer 5행이 추가됐다.

조회에 쓴 SQL (세션 ID는 실행 결과로 바꾼다):
```sql
select posting_source, posting_structured->>'posting_id', jsonb_array_length(posting_structured->'keywords'),
       (select count(*) from questions q where q.session_id = s.id)
from sessions s where id in ('<session_id>', ...);
select node, status, input_summary, output_summary, tokens from run_logs
where node = 'posting_structuring' and started_at > now() - interval '5 minutes';
```

### 2-3. 세션 행을 먼저 저장하도록 바꾼 뒤 (`check_sessions.py`)
세션 저장 → 구조화(`session_id` 전달) → 결과·질문 저장. 실패하면 세션 행을 지운다. 합친 스크립트를 처음 실행한 결과이기도 하다.

| 단계 | 결과 |
|---|---|
| 공고 4가지 | 2-2와 같음 (201 `wanted`, 201 `text`, 201 `text`, 502 `JOB_POSTING_FAILED`) |
| 답변 흐름 | 생성 201, 시도 1·2, 종료 `ended`, 종료 후 409 `SESSION_ENDED` |
| `run_logs` | `posting_structuring` 4건 모두 `success`이고 각 세션 ID에 연결됨 (원티드 1, 텍스트 3) |
| 502 경우 | 세션을 만든 뒤 지워 최근 10분 세션이 4개만 남음. 원티드 조회에서 실패해 LLM을 부르지 않아 구조화 로그는 없음 |

단위 테스트 74개 통과 (구조화에 저장된 세션 ID가 넘어감, 질문 저장 실패 시 세션 없음 추가).

### 2-4. 이력서 구조화·질문 생성 연결 뒤 (26.10.28, `check_sessions.py`)
master(F1-2 #23, F1-4 #28)를 합쳐 `resume_text`를 받고, 세션 저장 → 이력서·공고 구조화(동시) → 질문 생성 → 저장 순서가 됐다. 이력서는 가상 텍스트 한 줄(항목 1개). 에이전트가 실행했다.

| 경우 | 결과 | 생성 시간 | `run_logs` (ms) |
|---|---|---|---|
| 원티드 ID 394235 | 201 | 16.4초 | 이력서 2,272 ∥ 공고 5,108 → 질문 4,683 + 재시도 4,301 |
| 텍스트만 | 201 | 5.7초 | 이력서 1,539 ∥ 공고 1,581 → 질문 3,844 |
| 없는 ID `1` + 텍스트 | 201 | 9.5초 | 이력서 1,662 ∥ 공고 1,403 → 질문 3,715 + 재시도 3,720 |
| 없는 ID `1`만 | 502 `JOB_POSTING_FAILED`, 세션 없음 | 0.3초 | 이력서 구조화가 취소됨(`timeout`, `session_id` null) |
| 답변 흐름 (`data_scientist`, 연습) | 생성 201(질문 5개 출력), 시도 1·2, 종료 `ended`, 종료 후 409 `SESSION_ENDED` | - | 질문 4,189 + 재시도 3,624 |

- 생성 시간은 대략 (이력서·공고 구조화 중 긴 쪽) + 질문 생성(약 4초)이다. 재시도하면 4초쯤, 원티드 경로는 조회·긴 본문 구조화로 3~4초 더 걸린다
- 질문 생성 재시도 4번 중 3번: 금지어는 0건이고, 같은 이력서 항목을 질문 3개 이상에 쓴 경우(`MAX_SAME_BASIS`)다. 가상 이력서에 항목이 하나뿐이라 생긴 것으로 보인다. 실제 이력서 길이에서 재시도 비율은 확인하지 않았다 (F1-4)
- 공고가 실패하면 이력서 구조화를 취소하도록 바꿨다. `asyncio.gather`는 다른 작업을 취소하지 않아, 운영 서버에서는 결과를 버릴 LLM 호출이 끝까지 돌았다. 이 실행의 `timeout` 기록은 TestClient가 요청을 끝내며 취소한 것이다
- 질문 문구는 공고·이력서 내용을 반영했다 (예: "RAG 기반 사내 검색 구축 프로젝트에서 비즈니스 질문을 분석 가능한 문제로…")

단위 테스트 132개 통과.

### 2-5. 페르소나 연결과 질문 5개 답변 (26.10.28, `check_sessions.py`)
master의 F6-1(#29)을 병합해 `persona`를 질문 생성에 넘긴다. 답변 흐름은 질문 5개에 한 번씩, 첫 질문에 한 번 더 답하도록 바꿨다 (F2-1 완료 조건 "질문 N개의 답변이 순서대로 저장되고 종료 상태").

| 경우 | 결과 | 생성 시간 |
|---|---|---|
| 원티드 ID 394235 | 201 | 17.8초 |
| 텍스트만 | 201 | 11.8초 |
| 없는 ID `1` + 텍스트 | 201 | 11.1초 |
| 없는 ID `1`만 | 502 `JOB_POSTING_FAILED`, 세션 없음 | 0.2초 |
| 답변 흐름 (`data_scientist`, `strict`, 연습) | 생성 201, 시도 1·1·1·1·1·2, 종료 `ended`, 종료 후 409 `SESSION_ENDED` | - |

- 질문 생성 뒤 `question_persona` 호출(2.3~3.6초)이 더해져 2-4보다 약 3~6초 느리다. 이번에는 네 세션 모두 질문 생성을 재시도했다 (가상 이력서 항목 1개, 2-4와 같은 이유로 보임)
- `strict` 말투가 적용됐다 (예: "…구체적으로 설명하십시오")
- 스크립트 출력에 `RuntimeError: Event loop is closed` 트레이스백이 한 번 섞였다. 응답과 DB 기록에는 영향이 없었다. 502 경우만 따로 돌리면 나오지 않았다. TestClient가 요청마다 이벤트 루프를 닫고, LLM 모듈들이 호출마다 만든 OpenAI 클라이언트를 닫지 않아 나중에 정리되며 나는 것으로 보이나 원인은 확인하지 않았다 (uvicorn은 루프 하나를 계속 쓴다)

## 3. 발견한 점과 남은 일
- 2-2 실행 때는 `posting_structuring` 로그의 `session_id`가 비어 있었다. 구조화가 세션 저장보다 먼저라서다. 세 가지 해결안(서버 안 순서 변경, 세션 상태 추가, API 분리) 중 순서 변경을 골라 반영했다 (2-3)
- 원티드 공고의 키워드가 16개 나왔다 (15개 요청). #27에 이미 적힌 문제와 같다
- 원티드 본문 가공 저장은 [제안: 10.27]이다. 원티드 이용 허락은 프로젝트 용도로 확인받은 키 발급으로 본다 (10.28, PRD 10번). 이소정 확인 전
- 실패해서 세션을 지운 경우, 실패한 노드의 로그는 `session_id`가 null이 된다 (`on delete set null`). 실패 로그까지 연결하려면 세션 상태에 `failed`를 추가하는 스키마 변경이 필요하다. 생성 시간(2-4, 텍스트 경로 약 6~10초)을 보고 비동기 전환과 함께 정한다 (10.28 결정: 지금은 순서 변경안 유지)
- 같은 질문 동시 업로드: 두 번째가 unique 제약에 걸리면 409 `ATTEMPT_LIMIT_EXCEEDED`로 돌려준다 (10.28, 이소정 리뷰 반영). 실제 동시 요청은 재현하지 않았고, 개발용 Supabase에 같은 시도 번호를 넣으면 `23505` 오류가 오는 것과 테스트로 확인했다
- 확인하지 않은 것: 롤백 삭제 자체가 실패하는 경우(경고 로그만 남음), 마감된 원티드 공고
- DB에 남은 가상 세션 16개: `b84bbbb8`(2-1), `62df90af`, `aac6424b`, `66126b7a`(2-2), `67f9bb31`, `016a9335`, `93a8d912`, `76ecbd02`(2-3), `c3260038`, `2aa10a21`, `2b79c4fa`, `2c5e9594`(2-4), `ff534220`, `0ffd8434`, `46b50110`, `4d699ab5`(2-5). 세션 삭제 기능이 없어 그대로 둔다
