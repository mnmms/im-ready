# i'm ready

서비스명은 i'm ready다 [확정: 10.22]. 저장소 이름은 아직 `interview-ai`이며 바꾸기로 했으나 새 이름은 [미정]이다.

이력서와 채용공고를 넣으면 AI 면접관이 직무 역량에 맞춘 경험면접 질문을 음성으로 하고, 답변의 내용과 전달력을 분석해 해석형 피드백을 돌려주는 면접 준비 서비스.

> 상태: MVP 개발 시작. 백엔드·프론트엔드 골격만 있다 (F0-4). 표기 **[확정]** / **[제안]** / **[미정]** 은 [docs/README.md](docs/README.md)를 따른다.

## 협업자 시작하기
1. [docs/README.md](docs/README.md)에서 문서 위치를 확인한다.
2. [docs/TEAM_BOARD.md](docs/TEAM_BOARD.md)에서 내 역할 태그의 작업, 선행 작업, 완료 조건을 확인한다.
3. 클론 직후 커밋 메시지 검사 훅을 켠다. (클론마다 한 번)
   ```bash
   git config core.hooksPath .githooks
   ```
   PowerShell이면 `scripts/setup-hooks.ps1`, bash면 `scripts/setup-hooks.sh`를 실행해도 된다. `.ps1`이 실행 정책에 막히면 위 한 줄 명령을 쓴다.
4. 작업 전에 브랜치를 만든다. (제안: `feature/<작업ID>-<slug>`)
5. 커밋은 `type(작업ID): 한국어 요약` 형식으로 쓴다. 예: `docs(F3-1): BARS 루브릭 초안 작성`. type 목록과 세부 규칙은 [docs/COLLABORATION.md](docs/COLLABORATION.md)의 **커밋 규칙(5번)** 을 본다. 형식이 틀리면 훅이 커밋을 거절한다.
6. API, 공통 구조, 상대 담당 코드를 바꿀 때는 먼저 팀에 공유한다.

AI 에이전트를 쓴다면 [AGENTS.md](AGENTS.md)가 공통 지침이다.

## 차별점 [확정]
- **근거 있는 평가**: 직무별 역량과 BARS 행동 앵커로 채점하고 근거가 된 답변 문장을 인용한다.
- **해석형 피드백**: 숫자가 아니라 "말이 빠르고 호흡이 짧아 긴장해 보일 수 있어요"처럼 문장으로 알려준다.
- **반복 연습과 성장 확인**: 연습 모드에서 다시 말해 보고, 회차별·직무별 기록으로 나아진 정도를 본다.

## 사용 기술
- [확정] LLM(OpenAI), STT, TTS, Python(uv), 프론트엔드 React + Vite + TypeScript, 저장소 Supabase, 채용공고 원티드 API
- [확정: 10.22] 백엔드 FastAPI, 배포 프론트엔드 Vercel·백엔드 Render
- [확정: 10.26] MVP 모델: LLM `gpt-4o-mini`, STT `whisper-1`, TTS `tts-1`(`alloy`). 후보 비교는 개발 이후 실험한다

스택 상세와 선택 이유는 [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## 핵심 기능 (MVP) [확정]
요구사항 상세는 [docs/PRD.md](docs/PRD.md).

| ID | 기능 |
|---|---|
| REQ-01 | 이력서(텍스트 PDF) 파싱 → 역량 기반 맞춤 질문 생성 |
| REQ-02 | 음성 답변 → STT (단어별 타임스탬프) |
| REQ-03 | 음성 지표: 말 속도, 휴지 길이, 습관어, 음량, 톤, 떨림 |
| REQ-04 | BARS 루브릭 평가 (STAR 추출, 역량별 1~5점, 근거 문장) |
| REQ-05 | TTS 질문 읽기 |
| REQ-06 | 면접관 페르소나 선택 |
| REQ-07 | 종합 리포트 화면 (실전 모드) |
| REQ-08 | 채용공고 입력 (원티드 API) |
| REQ-09, 10 | 연습 모드(질문 선택 반복, 답변별 피드백, 질문 단위 리포트) / 실전 모드(종합 리포트) |
| REQ-11, 12 | 단일 계정 로그인과 기록 저장, 회차별·직무별 관리 페이지 |
| REQ-13 | 평가 검증 (사람-AI 채점 일치도) |
| REQ-14 | 배포 |
| REQ-15 | 영상(비전) 분석 (시선·정면 응시 등) |

영상(비전)은 MVP에 포함해 개발하기로 했다 [확정: 10.26]. 꼬리질문과 면접관 꾸미기는 확장 단계다.

## 구조
| 경로 | 설명 |
|---|---|
| `AGENTS.md`, `CLAUDE.md` | 에이전트 지침 |
| `docs/` | 기획·구조·API·협업·작업 현황·보고·회의 기록 |
| `backend/` | API 서버 (FastAPI 골격, [backend/README.md](backend/README.md)) |
| `frontend/` | 웹 화면 (`web/`에 React 골격, `dashboard/`는 [미정]. [frontend/README.md](frontend/README.md)) |
| `data-analysis/` | 데이터 분석 기록과 코드 (README만 있음) |
| `model-labs/` | 모델 성능 테스트와 개선 기록과 코드 (README만 있음) |
| `data/samples/` | 가상 샘플 데이터 |
| `scripts/` | 보조 스크립트 (훅 설치 `setup-hooks.*` 포함) |
| `tools/` | 팀원이 개발·검증에 쓰는 도구 (샘플 답변 채점 페이지 등) [제안] |
| `.githooks/` | 커밋 메시지 검사 훅 |

## 시작하기
사전 준비: [uv](https://docs.astral.sh/uv/), [Node.js](https://nodejs.org/) 22 이상 설치.

**백엔드** (저장소 루트에서)
```bash
cp .env.example .env   # bash. 키를 채운다 (.env는 커밋 금지)
uv sync                # Python 3.12 환경과 의존성 설치
uv run pytest          # 테스트
uv run uvicorn app.main:app --app-dir backend --reload --env-file .env
```
http://localhost:8000/health 가 `{"status":"ok"}`이면 정상이다. API 문서는 http://localhost:8000/docs.

**프론트엔드** (새 터미널)
```bash
cd frontend/web
cp .env.example .env   # VITE_USE_MOCK=true면 백엔드 없이 목 데이터로 동작
npm install
npm test               # 테스트
npm run dev
```
http://localhost:5173 에서 직무를 고르고 이력서 PDF와 공고를 넣은 뒤 "다음: 면접 설정" → "다음: 준비" → "준비됐어요, 면접 시작"을 누르면(F1-5, 준비 루틴 동안 질문을 만든다) 첫 질문이 나오고, 마이크로 녹음해 올린 뒤 "다음 질문"으로 5개를 진행한다 (마이크 허용 필요, 크롬 기준). 백엔드와 연결하려면 `frontend/web/.env`의 `VITE_USE_MOCK=false`로 바꾸고 백엔드를 띄운다. 백엔드는 세션을 Supabase에 저장하므로(F2-1) 루트 `.env`에 `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`가 있어야 하고, 세션을 만들 때 LLM과 원티드를 부르므로 `LLM_API_KEY`(없으면 `OPENAI_API_KEY`), `WANTED_CLIENT_ID`, `WANTED_CLIENT_SECRET`도 필요하다. 또 개발용 사용자 시드(`apply_schema.py --seed`)가 적용돼 있어야 한다. 테스트(`uv run pytest`)는 DB 없이 돈다.

PowerShell에서는 `cp`를 `Copy-Item`으로 바꾼다.

## 개인정보 원칙
- 회차별 비교를 위해 면접 기록을 저장한다. 음성·이력서 원본 보관 여부는 [미정]이다 ([PRD.md](docs/PRD.md) 9번).
- 실제 개인정보는 커밋하지 않는다. 샘플은 가상 데이터만 쓴다.
- API 키는 `.env`로만 관리하고 `.env.example`만 커밋한다.

작업 현황은 [docs/TEAM_BOARD.md](docs/TEAM_BOARD.md), 협업·커밋 규칙은 [docs/COLLABORATION.md](docs/COLLABORATION.md)를 본다.
