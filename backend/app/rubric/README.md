# 평가 기준 (BARS 루브릭, F1-1·F3-1)

사용자 답변을 평가하는 기준의 **원본**이다 ([PRD.md](../../../docs/PRD.md) REQ-04, REQ-13, 8번). 백엔드가 평가할 때마다 이 파일을 읽어 평가 프롬프트를 만든다. 위치와 형식은 [제안: 10.27]이다 (아래 "왜 여기에 두나").

| 파일 | 내용 |
|---|---|
| [ai_engineer.toml](ai_engineer.toml) | AI 엔지니어 역량 5개 |
| [data_scientist.toml](data_scientist.toml) | 데이터 사이언티스트 역량 5개 |
| [`__init__.py`](__init__.py) | `load(job)`, `version(job)`, `competency(job, id)` |

역량을 왜 골랐는지(NCS 연결, 공고 조사)는 [docs/research/competency-basis.md](../../../docs/research/competency-basis.md)에 있다. 독립 채점과 AI 채점 비교 같은 검증 실험은 [model-labs/rubric/](../../../model-labs/rubric/README.md)에서 한다.

## 파일 형식
```toml
job = "ai_engineer"
version = "v1"                 # 문장을 고치면 올린다. sessions·attempts의 rubric_version에 기록된다
status = "..."                 # [제안]/[확정] 상태
scoring_rules = ["..."]        # 모든 역량에 공통인 채점 규칙

[[competencies]]               # 직무마다 5개. 세션 질문 5개와 하나씩 짝을 이룬다
id = "problem_solving"         # 저장 키(competency_id). 확정 뒤 바꾸지 않는다
name = "..."
definition = "..."
indicators = ["..."]           # 행동지표
counter_indicators = ["..."]   # 반증지표
weaknesses = [                 # 약점 태그. 평가 뒤 Decisions API가 이 목록에서만 골라 attempts.weakness_tags에 저장한다
  { id = "problem_solving.no_root_cause", label = "..." },   # id는 "<역량 id>.<키>", 저장 키라 바꾸지 않는다
]

[competencies.anchors]         # 최소 1·3·5점. 2·4점은 scoring_rules로 판단한다
1 = "..."
3 = "..."
5 = "..."
```
- TOML은 Python 표준 라이브러리(`tomllib`)로 읽어 의존성이 없다. 사람이 문장을 고치기 쉽고 주석을 달 수 있다
- 역량 ID는 두 직무 전체에서 겹치지 않는다. DB `competencies.id`가 두 직무를 합쳐 하나의 키이기 때문이다. 테스트(`backend/tests/test_rubric.py`)가 확인한다

## 작성 규칙
- 역량마다 **정의 → 행동지표 → 반증지표 → BARS 앵커(1~5점)** 순서로 쓴다. 최소 1·3·5점에는 구체적인 행동 앵커를 둔다
- 앵커 문장은 직무별로 다시 쓴다. 범용 앵커를 모든 직무에 재사용하지 않는다
- 공통 채점 규칙(STAR로 읽기, 가정형 답변은 1점, 2·4점 판단, 판단 근거)은 각 파일의 `scoring_rules`에 있다

## 버전과 개정
- 문장을 하나라도 고치면 `version`을 올린다 (`v1` → `v2`). 번호는 master에 병합될 때 올린다 (`docs/VERSIONS.md` [제안], PR #18)
- 회차별 비교는 같은 `rubric_version`끼리만 잇고, 버전이 바뀐 지점은 끊어 표시한다 (10.23 회의록 부록 논의안 [미정])
- 고칠 때마다 아래 개정 이력에 날짜, 바꾼 내용, 근거(평가셋 결과 등)를 적는다

## 왜 여기에 두나 [제안: 10.27]
처음에는 `model-labs/rubric/README.md`의 마크다운 표가 원본이었다 (ARCHITECTURE 2번). 아래 이유로 옮기는 것을 제안한다. 10.26 회의에서 "rubric 위치 결정"이 [미정]으로 남아 있어 이 제안으로 정한다.
- **서비스가 매번 읽는 설정이다.** 실험 폴더(`model-labs/`)에 두면 `backend/`만 배포할 때 읽지 못한다 (예전 README의 경고)
- **기계가 읽는 형식이어야 한다.** 사람이 읽는 문서의 표를 잘라 쓰면 문장 하나만 고쳐도 파싱이 깨진다. 조사 내용과 설정이 한 파일에 섞여 있었다
- **버전이 있어야 한다.** `rubric_version`은 평가 결과 저장 키 [확정: 10.26]인데, 표에는 버전이 없었다
- 그래서 세 가지로 나눴다: 평가 기준은 `backend/app/rubric/`(TOML), 근거 조사는 `docs/research/`, 검증 실험은 `model-labs/rubric/`

## 개정 이력
- 26.10.30 (박은영): 역량마다 약점 태그(`weaknesses`) 4개를 추가했다 [제안]. 행동지표·반증지표·앵커에서 빠지기 쉬운 항목을 골랐다. 채점 문장은 바꾸지 않아 `version`은 v1 그대로다. 회차 간 비교 키는 태그 id다
- 26.10.27 (이소정): 역량 목록(ID, 이름, 정의)을 확인해 [확정]으로 바꿨다 (PRD 10번). 행동지표·반증지표·앵커는 사람 채점 검증 전이라 [제안]으로 둔다
- 26.10.27 (v1, 이소정): `model-labs/rubric/README.md`의 표를 이 폴더의 TOML로 옮겼다. 문장은 바꾸지 않았고, 행동지표·반증지표를 문장 단위 목록으로 나눴다. 옮긴 내용이 원문 표와 같은지 문장 단위로 대조했다
- 26.10.26 (박은영): 행동지표 문장을 NCS 능력단위의 수행준거 표현(정량 측정, 원인 파악, 검증, 평가 지표 정의, 운영 성능 평가)에 맞춰 다듬었다. 근거는 [직무수행능력 조사](../../../docs/research/ncs-job-units.md)
- 26.10.26 (박은영): 역량 목록, NCS 연결, BARS 앵커 초안 작성. 근거는 [NCS 조사](../../../docs/research/ncs-common-competency.md)와 [원티드 공고 조사](../../../docs/research/wanted-postings.md). 구 NCS 영역 명칭(기술능력, 정보능력, 조직이해능력)을 2025.12 개편 체계로 바꿨다. 사람 채점 검증 전이라 앵커는 [제안]이다
