# backend

API 서버 (세션 생성, 질문, 답변 업로드, 리포트, 기록). Python + FastAPI.

| 경로 | 설명 |
|---|---|
| `app/main.py` | 앱, CORS, 라우터 등록, `GET /health` |
| `app/errors.py` | API 공통 오류 형식 (`ApiError`, 검증 오류 → 400 `INVALID_REQUEST`, DB 연결 실패·시간 초과·끊김 → 503 `DB_UNAVAILABLE`) |
| `app/auth.py` | 임시 토큰 인증 (F7-1에서 실제 로그인으로 교체) |
| `app/sessions.py` | 세션 생성(이력서·공고 구조화, 질문 생성), 답변 시도 저장, 종료 (F2-1) |
| `tests/` | pytest |

실행과 테스트는 저장소 루트에서 한다 (루트 [README.md](../README.md) "시작하기"). 환경 변수 `CORS_ORIGINS`(쉼표 구분, 기본 `http://localhost:5173`)로 프론트엔드 주소를 허용한다.
