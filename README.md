# interview-ai

이력서를 올리면 AI 면접관이 음성으로 질문하고, 내 답변을 분석해 해석형 피드백을 돌려주는 면접 준비 서비스.

> 상태: 기획·문서 준비 단계 (코드 없음). 표기 **[확정]** / **[제안]** / **[미정]** 은 [docs/README.md](docs/README.md)를 따른다.

## 협업자 시작하기
1. [docs/README.md](docs/README.md)에서 문서 위치를 확인한다.
2. [docs/TEAM_BOARD.md](docs/TEAM_BOARD.md)에서 내 역할 태그의 작업, 선행 작업, 완료 조건을 확인한다.
3. 클론 직후 커밋 메시지 검사 훅을 켠다. (클론마다 한 번)
   ```bash
   git config core.hooksPath .githooks
   ```
   PowerShell이면 `scripts/setup-hooks.ps1`, bash면 `scripts/setup-hooks.sh`를 실행해도 된다. `.ps1`이 실행 정책에 막히면 위 한 줄 명령을 쓴다.
4. 작업 전에 브랜치를 만든다. (제안: `feature/<작업ID>-<slug>`)
5. 커밋은 `type(작업ID): 한국어 요약` 형식으로 쓴다. 예: `docs(D1-1): rubric 초안 작성`. type 목록과 세부 규칙은 [docs/COLLABORATION.md](docs/COLLABORATION.md)의 **커밋 규칙(5번)** 을 본다. 형식이 틀리면 훅이 커밋을 거절한다.
6. API, 공통 구조, 상대 담당 코드를 바꿀 때는 먼저 팀에 공유한다.

AI 에이전트를 쓴다면 [AGENTS.md](AGENTS.md)가 공통 지침이다.

## 차별점 [확정]
- **꼬리질문 루프**: 답변의 빈 곳을 짚는 꼬리질문을 이어서 던진다.
- **해석형 피드백**: 숫자가 아니라 "말이 빠르고 호흡이 짧아 긴장해 보일 수 있어요"처럼 문장으로 알려준다.

## 사용 기술
- [확정] LLM, STT, TTS, Python(uv), 프론트엔드 React + Vite + TypeScript, 저장소 Supabase
- [제안] 백엔드 FastAPI
- [미정] STT·LLM·TTS 업체 (한국어 샘플 비교 후 결정)

스택 상세와 선택 이유는 [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## 핵심 기능 (MVP) [확정]
요구사항 상세는 [docs/PRD.md](docs/PRD.md).

| ID | 기능 |
|---|---|
| REQ-01 | 이력서 PDF 텍스트 추출 → LLM 질문 생성 |
| REQ-02 | 음성 답변 → STT (단어별 타임스탬프) |
| REQ-03 | 음성 지표: 말 속도, 휴지 길이, 습관어 카운트, 음량 |
| REQ-04 | rubric 기반 평가 (STAR, 근거·수치, 질문 적합도, 이력서 일관성) + 꼬리질문 1단계 |
| REQ-05 | TTS 질문 읽기 |
| REQ-06 | 페르소나 2종 (천사 / 사나운) |
| REQ-07 | 종합 피드백 리포트 화면 |

## 구조
| 경로 | 설명 |
|---|---|
| `AGENTS.md`, `CLAUDE.md` | 에이전트 지침 |
| `docs/` | 기획·구조·API·협업·작업 현황·보고·회의 기록 |
| `backend/` | API 서버 (폴더만 있음) |
| `frontend/` | 웹 화면 (폴더만 있음. `web/`은 W1-1에서 세팅, `dashboard/`는 [미정]) |
| `ai/` | 질문 생성, STT·TTS, 음성 지표, 평가 (폴더만 있음) |
| `data/samples/` | 가상 샘플 데이터 |
| `scripts/` | 보조 스크립트 (훅 설치 `setup-hooks.*` 포함) |
| `.githooks/` | 커밋 메시지 검사 훅 |

## 시작하기
사전 준비: [uv](https://docs.astral.sh/uv/) 설치.

```bash
cp .env.example .env   # bash. 키를 채운다 (.env는 커밋 금지)
uv sync                # Python 3.12 환경 생성
```

PowerShell에서는 첫 줄을 `Copy-Item .env.example .env`로 바꾼다.

프론트엔드 실행 방법은 스택 확정 후 추가한다.

## 개인정보 원칙
- 이력서·음성은 세션 종료 후 삭제가 기본이다.
- 실제 개인정보는 커밋하지 않는다. 샘플은 가상 데이터만 쓴다.
- API 키는 `.env`로만 관리하고 `.env.example`만 커밋한다.

## 일정 [가정, 확인 필요]
- 기획 발표: 2026-10-23(금)
- 개발: 2026-10-26 ~ 11-06 (11/6 오후는 버퍼)
- 최종 발표: 미정

작업 현황은 [docs/TEAM_BOARD.md](docs/TEAM_BOARD.md), 협업·커밋 규칙은 [docs/COLLABORATION.md](docs/COLLABORATION.md)를 본다.
