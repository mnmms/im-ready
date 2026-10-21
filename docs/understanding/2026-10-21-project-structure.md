# 프로젝트 구조 설명 자료

- 설명 범위: 저장소의 폴더가 각각 무슨 일을 하고, 서비스와 개발 작업이 그 폴더들을 어떻게 지나가는지
- 근거 파일·문서: [README.md](../../README.md), [PRD.md](../PRD.md) 3·4번, [ARCHITECTURE.md](../ARCHITECTURE.md) 2·3번, [COLLABORATION.md](../COLLABORATION.md) 1·2·5번, [TEAM_BOARD.md](../TEAM_BOARD.md), [AGENTS.md](../../AGENTS.md), 실제 폴더 목록(`git ls-files`)
- 확인 기준일: 2026-10-21 (PRD 2차 초안과 기능 단위 마일스톤 전환을 반영해 다시 확인)
- 대상 독자: 이 프로젝트의 협업자
- 작성: 에이전트(Claude) 초안, 사용자 요청
- 구현 상태: **구현 코드가 아직 없다.** 아래 폴더는 대부분 README만 있고, 구조 중 일부는 제안이다
- 확인한 팀원: 미확인
- 읽을 출발점 3개:
  1. [README.md](../../README.md): 서비스 소개와 시작하는 방법
  2. [ARCHITECTURE.md](../ARCHITECTURE.md) 2번: 폴더 구조 표의 원본
  3. [AGENTS.md](../../AGENTS.md): 작업 시작 순서와 지킬 규칙

표기: **확인** = 실제 폴더나 문서로 확인한 사실, **의도** = 우리가 정한 이유, **추정** = 아직 검증하지 못한 것

## 1. 큰 그림

저장소는 네 묶음으로 보면 쉽다.

| 묶음 | 폴더·파일 | 한마디 |
|---|---|---|
| 서비스 | `backend/`, `frontend/` | 사용자가 쓰는 앱을 만드는 곳 |
| 분석·테스트 | `data-analysis/`, `model-test/`, `data/samples/` | 데이터를 살펴보고 모델 성능을 재고 개선하는 곳 |
| 문서 | `docs/`, `README.md`, `AGENTS.md`, `CLAUDE.md` | 무엇을 왜 어떻게 만드는지 적는 곳 |
| 개발 도구 | `.githooks/`, `scripts/`, `pyproject.toml`, `.env.example` | 같은 환경과 규칙으로 일하게 돕는 곳 |

**폴더별 역할과 지금 상태 (확인)**

| 폴더 | 역할 | 상태 | 주 담당 태그 |
|---|---|---|---|
| [backend/](../../backend/README.md) | API 서버(세션, 업로드, 리포트, 기록), 이력서 PDF 텍스트 추출, 원티드 API 연동, 인증, 모델 호출·음성 지표·평가 모듈, 프롬프트 | README만 있음 [제안] | BE, 연결은 AI |
| [frontend/](../../frontend/README.md) | 화면. 하위 `web/`(사용자용: 면접 진행, 피드백·리포트, 회차별·직무별 관리 페이지)과 `dashboard/`(운영용) | `web/` 생성 전, `dashboard/`는 [미정] | FE |
| [data-analysis/](../../data-analysis/README.md) | 데이터 분석 기록과 코드 | README만 있음 [제안] | AI |
| [model-test/](../../model-test/README.md) | 모델 성능 테스트와 개선 기록. 하위 [rubric/](../../model-test/rubric/README.md)가 평가 기준 원본 | README와 rubric/ 있음 [제안] | AI |
| [data/samples/](../../data/samples/README.md) | 분석·테스트에 쓰는 **가상** 샘플 데이터 | README만 있음 | 모두 |
| [docs/](../README.md) | 기획, 구조, 입출력, 협업 규칙, 작업 현황, 회의록, 설명 자료 | 초안 있음 | 모두 |
| `scripts/` | 훅 설치 같은 설치·유틸 스크립트 | `setup-hooks.*` 있음 | 모두 |
| `.githooks/` | 커밋 메시지 형식을 검사하는 훅 | `commit-msg` 있음 | 모두 |

루트 파일은 이렇다. `pyproject.toml`과 `.python-version`은 Python 환경(uv) 설정, `.env.example`은 환경 변수 견본(진짜 키는 `.env`에만), `.gitignore`는 개인정보와 키가 커밋되지 않게 막는 설정이다.

## 2. 실제 흐름

**서비스가 한 번 도는 길** (**확인**: PRD 4번 플로우, ARCHITECTURE 3번의 그림. 구현은 아직 없다)

```
사용자 → frontend/web 에서 직무 선택, 이력서 PDF 업로드, 채용공고 입력(원티드 ID 또는 텍스트),
         면접관 페르소나와 모드(연습/실전) 선택
       → backend: PDF 텍스트 추출, 공고 구조화 → LLM 역량별 맞춤 질문 생성 → TTS로 질문 읽기
사용자 → frontend/web 에서 음성으로 답변
       → backend: STT → 음성 지표 계산 → BARS 루브릭 평가
       → 연습 모드: 답변별 피드백 (다시 말하기 가능) / 실전 모드: 바로 다음 질문
       → 끝나면 종합 리포트 (두 모드 모두) → Supabase에 기록 저장 → 회차별·직무별 관리 페이지
```

꼬리질문과 영상(시선·자세) 분석은 확장 단계라 이 흐름에 없다. 로그인은 F7 전까지 로그인된 것으로 가정하고 임시 토큰을 쓴다 (**확인**: PRD 6번, API.md 공통).

평가 단계에서 backend는 [model-test/rubric/](../../model-test/rubric/README.md)의 기준을 읽어서 평가 프롬프트를 만든다. 그래서 이 파일은 서비스가 실행 중에 쓰는 파일이다.

**개선이 돌아가는 길** (**의도**)

```
data-analysis/ 에서 데이터와 결과를 살펴본다
model-test/    에서 STT 후보, 프롬프트, rubric을 시험하고 비교한다
   → 좋은 결과가 나오면 backend/ 의 프롬프트를 고치거나 rubric을 개정한다
   → 판단과 이유는 ARCHITECTURE.md 4번(선택 이유)에 적는다
```

**개발 작업이 지나가는 길** (**확인**: COLLABORATION.md)

```
작업 보드에서 태스크 확인 → 태스크 단위 브랜치(feature/F3-4-<slug>) → 커밋 (훅이 형식 검사) → PR → 병합(사람) → 보드 상태 갱신
```

작업은 기능(F0~F9)과 발표 준비(P)로 묶이고, 기능마다 마지막 검수 태스크를 통과하면 그 기능이 끝난다 ([TEAM_BOARD.md](../TEAM_BOARD.md)). 커밋 형식은 `type(작업ID): 한국어 요약`이고 작업 ID는 `F3-4`, `P-1` 같은 형식이다. 보드 쓰기와 스냅샷 규칙은 [COLLABORATION.md](../COLLABORATION.md) 7번에 있다.

## 3. 이렇게 나눈 이유 (**의도**)

- **서비스와 실험을 나눴다.** 분석·실험용 패키지가 서비스 환경에 섞이지 않게 uv 그룹(`data-analysis`, `model-test`)으로 분리하고, 실제 음성과 이력서 같은 개인정보가 서비스 코드 폴더에 들어오지 않게 하기 위해서다.
- **`ai/` 폴더가 없다.** 모델 호출 코드는 backend가 직접 부르는 구조라 따로 폴더를 두지 않고 `backend/` 안에서 구현한다.
- **rubric 원본은 `model-test/`에 있다.** 기준은 개선과 보정이 반복되는 대상이어서 실험 쪽에서 관리하고, 프롬프트는 서비스 코드에 가까워서 `backend/`에 둔다.
- **Python 환경은 루트 하나다.** 하위 폴더에서 `uv` 명령을 실행해도 루트의 환경을 쓰고(`--dry-run`으로 확인), 의존성은 루트 `pyproject.toml`에서만 관리한다.
- **문서 이름은 가이드를 따른다.** `docs/`의 파일 이름과 구성이 프로젝트 문서 준비 가이드와 같다.

## 4. 아직 비어 있거나 조심할 곳

- **구현 코드가 없다.** `frontend/web/`도 아직 만들기 전이다. (**확인**)
- **배포는 MVP에 포함됐지만 플랫폼은 [미정]이고, 운영 대시보드도 [미정]이다.** (**확인**) `backend/`만 배포하면 폴더 밖의 `model-test/rubric/`을 못 읽을 수 있어 위치를 다시 정해야 한다. (**추정**)
- **backend가 폴더 밖 파일을 읽는 방식**(루트에서 실행하면 되는지)은 첫 구현 때 확인해야 한다. (**추정**)
- **작업판**은 artiboard로 정했지만 설치와 보드 생성 전이라, 지금은 [TEAM_BOARD.md](../TEAM_BOARD.md)가 임시 원본이다. (**확인**)
- **개인정보**: 음성과 PDF는 `.gitignore`가 막고 `data/samples/`만 예외다. 가상 데이터만 넣는다. (**확인**)

## 5. 문제가 생기면 먼저 볼 곳

| 상황 | 먼저 볼 곳 |
|---|---|
| 문서끼리 내용이 다르다 | [docs/README.md](../README.md)의 관리 원칙 (같은 정보의 원본은 한 곳) |
| 커밋이 거절된다 | [COLLABORATION.md](../COLLABORATION.md) 5번, `.githooks/commit-msg` |
| 훅이 동작하지 않는다 | 클론마다 `git config core.hooksPath .githooks`를 했는지 |
| 내 작업과 선행 작업을 모르겠다 | [TEAM_BOARD.md](../TEAM_BOARD.md) |
| 평가 점수가 이상하다 | [model-test/rubric/](../../model-test/rubric/README.md) |
| 환경이 안 만들어진다 | [README.md](../../README.md)의 "시작하기", 루트 `pyproject.toml` |
| 개인정보가 들어간 것 같다 | `.gitignore`, [AGENTS.md](../../AGENTS.md)의 원칙 |
