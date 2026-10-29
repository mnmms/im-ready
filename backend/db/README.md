# backend/db

Supabase DB 스키마(F0-8)와 확인용 도구. 모든 명령은 저장소 최상단에서 실행하고, `.env`에 `SUPABASE_DB_URL`이 있어야 한다. 처음에는 `uv sync`를 먼저 한다.

| 파일 | 역할 |
|---|---|
| `001_schema.sql` | 테이블 8개와 RLS 정의. 개발 중에는 이 파일을 고치고 DB를 초기화해 다시 적용한다. 데이터가 쌓인 뒤의 변경은 `002_….sql`로 추가한다 |
| `seeds/dev_user.sql` | 개발용 가상 사용자 3명(페르소나1~3) (`--seed`일 때만 적용) |
| `apply_schema.py` | SQL 파일을 DB에 적용 |
| `q.py` | DB를 읽기 전용으로 조회 |
| `check_run_logs.py` | 가상 노드 호출 3건(성공, 실패, 타임아웃)을 `run_logs`에 남겨 F0-9 로그 기록을 확인 |
| `check_sessions.py` | 세션 API를 원티드·LLM 실제 호출로 돌려 F2-1 저장을 확인 (실행마다 가상 세션 4개가 남는다. 정리 방법은 [미정], PRD 10번). 결과 기록은 [model-labs/f2-1-session-smoke/](../../model-labs/f2-1-session-smoke/README.md) |

테이블 구조의 요약은 [docs/ARCHITECTURE.md](../../docs/ARCHITECTURE.md)에 있다.

## 스키마 적용 (`apply_schema.py`)

```
uv run python backend/db/apply_schema.py --dry-run   # 실행할 파일만 보여 줌, DB에 보내지 않음
uv run python backend/db/apply_schema.py             # 스키마 적용
uv run python backend/db/apply_schema.py --seed      # 스키마 적용 + 개발용 시드
uv run python backend/db/apply_schema.py --inspect   # 이미 있는 테이블과 열 목록 (읽기 전용)
```

`create table if not exists`라서 여러 번 실행해도 안전하다. 이미 있는 테이블의 모양은 바꾸지 않는다.

## 조회 (`q.py`, 읽기 전용)

```
uv run python backend/db/q.py                                      # 테이블 목록
uv run python backend/db/q.py users                                # users 행 (기본 20행, -n 5로 변경)
uv run python backend/db/q.py "select * from sessions limit 5"     # 임의의 SQL
```

단어 하나는 테이블 이름으로, 그 외는 SQL로 처리한다. 읽기 전용이라 insert, update, drop은 DB가 거절한다.
