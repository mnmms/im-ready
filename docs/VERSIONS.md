# VERSIONS: 모델·프롬프트·루브릭 버전 기록 [제안: 26.10.26]

팀 합의 전 제안이다. 회의에서 아래 "정할 것"을 정하면 [확정]으로 바꾸고, 결정 내용은 이 문서가 원본이다. 다른 문서는 링크로 참조한다.

## 1. 왜 필요한가, 그리고 전제
- 회차별 점수를 비교하려면 **같은 구성(모델·프롬프트·루브릭)으로 만든 결과끼리** 비교해야 한다 (10.23 회의록 부록 논의안 [미정]: 루브릭 버전이 바뀐 지점은 끊어 표시한다).
- 전제 1: **역할마다 모델이 하나라고 가정하지 않는다.** 연습은 vLLM, 실전은 API처럼 모드에 따라, 또는 플로우의 단계(질문 생성, 평가, 피드백)에 따라 다른 모델을 쓸 수 있다.
- 전제 2: **여러 사람이 동시에 모델·프롬프트를 실험한다.** 번호를 각자 올리면 같은 번호가 서로 다른 내용을 가리키게 된다.

## 2. 기록 단위: "역할의 현재 값"이 아니라 "호출 한 번이 쓴 구성"
- **구성** = 제공처와 모델 + 생성 파라미터 + 프롬프트 + (평가라면) 루브릭.
- 어떤 노드가 어떤 구성을 쓰는지는 모드와 플로우에 따라 정하고, 그 선택은 설정 한 곳에 둔다 (위치는 정할 것 4).
- **원본은 `run_logs`다.** 노드 호출마다 그 호출이 실제로 쓴 구성을 남긴다.
- `attempts`, `reports`에는 **점수·리포트를 만든 호출의 구성만** 복사한다. 점수 비교 가능성은 평가 호출의 모델·프롬프트·루브릭이 정하기 때문이다. 질문 TTS나 피드백 호출은 `run_logs`로 추적한다.
- 그래서 `attempts.llm_model`의 뜻은 "평가에 쓴 LLM"이다.

## 3. 값 형식 [제안]
| 대상 | 형식 | 예 |
|---|---|---|
| 모델 | `<제공처>/<모델 ID>` | `openai/gpt-4o-mini`, `vllm/Qwen2.5-7B-Instruct`, `openai/whisper-1`, `openai/tts-1` |
| TTS 음색 | 모델과 별도로 | `alloy` |
| 프롬프트 | `v<번호>`. 모든 프롬프트(평가, 공고·이력서 구조화, 질문 생성, 페르소나, STT)가 버전 하나를 함께 쓰고, 어느 하나라도 바뀌면 올린다. 원본은 `backend/app/llm_config.py`의 `PROMPT_VERSION`. 어떤 프롬프트의 호출인지는 `run_logs.node`가 구분한다 | `v2` |
| 루브릭 | `v<번호>` (직무별 TOML의 `version`) | `v1` |
| 음성 지표 모듈 | `v<번호>` (열 이름 `metrics_module`이 대상을 구분한다) | `v1` |
| 영상 분석 모델 | MediaPipe 라이브러리 버전과 모델 파일 버전 | 라이브러리 `@mediapipe/tasks-vision 0.10.14`, Face 모델 `face_landmarker float16 v1`, Pose 모델 `pose_landmarker_lite float16 v1` (PoC 값) |
| 영상 관찰 계산 방식 | `v<번호>`. 우리가 정한 판정·요약 규칙과 기준값의 버전으로, 모델 버전과 별개다. 답변 요약의 `vision.module`에 담긴다. 버전별 차이는 [vision-baseline](../model-labs/vision-baseline/README.md) 7번 | `v2` |

- 로컬 모델(vLLM)은 양자화와 서빙 방식이 결과에 영향을 주므로 모델 ID에 포함하거나 `run_logs`에 따로 남긴다 (정할 것 3).
- 모델을 뺀 모든 버전은 `v<번호>`로 쓴다 [제안: 10.27] (이소정 의견, 회의에서 확정). 무엇의 버전인지는 열 이름(`metrics_module`, `rubric_version`, `prompt_version`)과 노드가 알려 준다.

## 4. 동시 실험 시 충돌을 막는 규칙 [제안]
1. **번호는 master에 병합된 것만 올린다.** 평가 프롬프트의 `v2`는 v2를 병합한 PR이 만든다. 병합 전에는 번호를 쓰지 않는다.
2. **실험 중에는 `exp-<이니셜>-<주제>`로 부른다.** 예: `exp-sj-strict-persona`, `exp-ey-gemma-eval`. 같은 번호를 두 사람이 동시에 쓸 일이 없다.
3. **같은 번호는 한 내용만 가리킨다.** 해시를 쓰지 않으므로 이 보장은 1번 규칙과 PR 검토로 한다. 번호를 올린 PR은 변경 이력(7번)에 행을 추가한다.
4. **실험 결과는 DB가 아니라 `model-labs/<주제>/`에 정리한다** (실험 조건, 입력 데이터 ID, 결과, 결론). `run_logs`에는 실험 태그(`exp-<이니셜>-<주제>`)를 남겨 두 곳을 잇는다 (정할 것 6).
5. **서비스 기본 구성은 모드·노드별로 한 곳에 정한다.** 실험 결과로 기본을 바꾸는 것은 PR로 하고, 변경 이력(7번)에 행을 추가한다. 그 전에는 실험이 서비스 기록을 바꾸지 않는다.

## 5. 시작 값 [확정: 10.26] 과 아직 정해지지 않은 것
모드·플로우별 구성은 아직 정해지지 않았고, 아래는 PRD 7번 기준의 시작 값이다. 모드별로 다르게 쓰기로 하면 이 표를 모드별 행으로 나눈다. 아래는 모델 ID이고, DB에 기록하는 값은 3번 형식(정할 것 2)을 따른다. 그 형식이 확정되면 `openai/gpt-4o-mini`, `openai/whisper-1`, `openai/tts-1`로 기록한다.

| 대상 | 시작 값 | 비고 |
|---|---|---|
| LLM | `gpt-4o-mini` | 연습 vLLM, 실전 API 같은 분리는 [미정]. 약점 태그만 `gpt-6-luna` [제안: 10.30] (7번) |
| STT | `whisper-1` | 로컬 Whisper 비교는 F8-3 [미정] |
| TTS | `tts-1`, 음색 `alloy` | 버전 기록 위치는 정할 것 5 |
| 음성 지표 모듈 | 아직 없음 (F3-3) | |
| 영상 분석 | MediaPipe Face Landmarker (PoC) | 모델·계산 위치·저장 여부 [미정] |
| 프롬프트 | 전체 `v1` (7번) | 26.10.30부터 프롬프트 전체가 버전 하나를 쓴다 |
| 루브릭 | 초안 (F3-1, `model-labs/rubric/`) | |

## 6. 정할 것 (회의 안건)
1. **기록 단위**: "호출별 구성은 `run_logs`가 원본, `attempts`·`reports`는 평가·리포트를 만든 호출의 구성만 복사"(2번)로 할지.
2. **값 형식**: 모델은 `<제공처>/<모델 ID>` [제안]. 그 밖의 버전은 `v<번호>` [제안: 10.27]. 확정되면 5번 시작 값 표기도 이 형식에 맞춘다.
3. **로컬 모델 기록 항목**: vLLM이면 양자화, 서빙 방식, 호출 위치(로컬, Render, 외부 API)를 어떻게 남길지. 데이터가 외부로 나가는지(개인정보)와도 연결된다. 10.23 부록의 모델 정보 항목이 후보다.
4. **모드·플로우별 모델 선택 설정**: 어디에 둘지(코드 상수, 설정 파일, 환경변수)와 실험용 덮어쓰기 방법. 이를 정해야 동시 실험이 서비스 기본값과 섞이지 않는다.
5. **TTS 버전 기록 위치와 `run_logs` 모델 열 이름**
   - 질문 음성은 저장하지 않고 요청 때 만든다. 그 호출이 쓴 TTS 모델과 음색은 `run_logs`의 `tts` 노드 행에 남긴다 (제안, 코드에는 반영함: F2-2). 모델은 `model` 열, 음색은 별도 열 없이 `input_summary.voice`에 넣는다. `questions`에 TTS 열은 두지 않는다.
   - `run_logs`의 모델 열은 `model`로 한다. STT·TTS 노드에도 쓰기 때문이다 [제안: 10.27] (이소정 의견, 코드와 스키마에는 반영함). `attempts`·`reports`는 역할이 분명해 `llm_model`, `stt_model`을 유지한다.
6. **실험 식별: `run_logs.tags` (text 배열)** [보류: 10.27]. 실험을 DB로 돌리기 시작할 때 다시 정한다
   - 호출에 태그를 여러 개 붙인다. 예: `{exp-sj-strict-persona, vllm}`. 태그가 비어 있으면 서비스 기본 호출이다.
   - 실험 태그는 4번 규칙대로 `exp-<이니셜>-<주제>`로 쓴다. 그 밖의 태그(예: `vllm`, `demo`)는 자유롭게 붙이되, 자주 쓰는 태그는 이 문서에 목록으로 적는다.
   - 비교한 다른 안: 실험 여부 true/false는 동시 실험이 섞여 어떤 실험인지 구분하지 못한다. 실험 ID 열 하나는 실험당 하나만 붙일 수 있다. 실험을 DB에 남기지 않으면 실험 호출과 서비스 호출이 `run_logs`에 섞인다.
   - 일반적으로 실험 관리·LLM 로그 도구(MLflow, W&B, LangSmith, Langfuse)는 실행에 실험 이름이나 태그를 붙인다 (일반 지식).
7. **모델 별칭과 실제 버전** (일반 지식, 이 저장소에서 확인하지 않음): `gpt-4o-mini`는 별칭이라 제공사가 가리키는 세부 버전이 바뀔 수 있다. 응답에 들어오는 실제 모델명을 함께 기록할지 정한다. `whisper-1`, `tts-1`은 세부 버전이 보이지 않아 확인 방법이 [미정]이다.
8. **비교선 규칙**: 구성이 바뀌면 회차별 비교선을 끊을지. 루브릭은 끊어 표시하자는 논의안이 있고, 모델·프롬프트는 정해진 것이 없다.

## 7. 변경 이력
서비스 기본 구성(모델, 프롬프트, 루브릭)을 바꿀 때 한 줄씩 추가한다. 실험은 여기에 쓰지 않고 `model-labs/`에 둔다. 최신이 위.

| 날짜 | 대상 | 바꾼 값 | 이유·근거 | 담당 |
|---|---|---|---|---|
| 26.10.30 | 질문 단위 리포트 prompt (`PROMPT_VERSION`, `question_report` 노드) | `v3`: 한 질문의 모든 시도를 받아 변화 요약과 남은 약점별 `keep`(답변 문장)·`add`(빈칸 있는 틀)를 쓰는 프롬프트(`backend/app/prompts/question_report.txt`). 추이와 해결·남은 STAR는 코드로 계산하고, 전사에 없는 `keep`과 빈칸 없는 `add`는 버린다 (`backend/app/question_report.py`). 서비스에 처음 붙는 프롬프트다 | v1 실측에서 예시가 답변에 없는 행동을 지어내서 바꿈. 사람·판정기 평가는 아직 없다 | 박은영 (F4-1) |
| 26.10.30 | 답변별 피드백 prompt (`PROMPT_VERSION`, `answer_feedback`·`feedback_persona` 노드) | `v3`: 중립 피드백(`backend/app/prompts/answer_feedback.txt`) 뒤 페르소나 말투만 바꾼다(`feedback_reword.txt`). 강점은 결과 > 행동 > 과제 > 상황 순으로 전사에서 인용, 보완점은 `in_answer`로 전사에 이미 있는지 먼저 찾고 있으면 코드에서 버림, 평가 5점이면 보완점 없음(코드로도 강제), 보완점이 하나도 안 남거나 이전 가이드와 유사도 0.8 이상이면 1회 재시도, 가이드는 덧붙일 내용을 특정. 비교 문장의 점수·STAR 변화는 코드가 저장된 값으로 쓰고 LLM은 이전 가이드 반영 여부(`guide_reflection`)만 쓴다 (`backend/app/practice_feedback.py`). 서비스에 처음 붙는 프롬프트다. 실험노트의 피드백 v1~v4, 리포트 v1~v2는 이 통합 버전 전의 실험 표기이고 마지막 안이 여기에 들어갔다 | v1 피드백 50개를 사람·판정기가 채점하고 기준을 합의해 고침. 실측 결과로 고침: v2 비교 문장의 STAR 오류는 코드로 옮겼고(v3), 이미 있는 내용 요구와 가이드 반복은 코드 검사로 바꿨다(v4). v4는 실측 1회뿐이고 사람·판정기 평가는 아직 없다 ([model-labs/practice-feedback](../model-labs/practice-feedback/README.md)) | 박은영 (F4-1) |
| 26.10.30 | 전체 prompt (`PROMPT_VERSION`, 모든 노드의 `prompt_version`) | `v2`: 프롬프트별로 따로 두던 버전 상수를 하나로 합쳤다. 새로 생긴 프롬프트는 약점 태그 질문(`run_logs` `weakness_tagging` 노드, `backend/app/evaluation.py`)뿐이고 평가 프롬프트와 스키마는 v1과 같다 | 평가 호출에 태그를 넣으면 5점이 사라져 호출을 분리했다 ([model-labs/weakness-tags](../model-labs/weakness-tags/README.md)) | 박은영 (F3-1 후속) |
| 26.10.30 | 약점 태그 모델 | `gpt-6-luna` (Decisions API, 태그마다 `predicate`, 확률 0.5 이상 저장) [제안] | 가상 답변 30개에서 `gpt-4o-mini` 분리보다 정밀도가 높고 지연이 짧다. 사람 라벨 전이라 기준값은 이후 실험으로 조정한다 ([model-labs/weakness-tags](../model-labs/weakness-tags/README.md)) | 박은영 (F3-1 후속) |
| 26.10.30 | 영상 관찰 계산 방식 (`vision.module`) | `v2` [제안]: 자세에 머리 기울기(머리가 한쪽 어깨 쪽으로 기운 각도, 화면 수평 기준. 11.04 병합 전에 개인 기준 대비에서 바꿈)와 기운 프레임 비율을 더함. 시선 판정은 v1과 같음 (`frontend/web/src/vision/features.ts`) | 몸을 크게 기울여도 답변 전체 중앙값에 안 잡히고, 고개를 기울여도 잡히지 않음. v1 녹화 4개와 고개만 기울이는 구간이 있는 posture.html 녹화 4개, 모두 8개로 v1과 같은 방법(격자 탐색, 하나씩 빼고 시험)으로 기준을 정함. 기운 프레임은 어깨선 3° 또는 머리 8° 초과, 안내는 어깨선 중앙값 2.5° 또는 기운 시간 55% 초과 ([model-labs/vision-baseline](../model-labs/vision-baseline/README.md) 6·7번) | 이소정 |
| 26.10.29 | 영상 관찰 계산 방식 (`vision.module`) | `v1` [제안]: 개인 기준 대비 고개 위아래 10°, 눈 점수 +0.2로 시선 이탈, 1.5초 이상 이어지면 1회, 어깨선 기울기 중앙값 3° | 녹화 4개로 정함 ([model-labs/vision-baseline](../model-labs/vision-baseline/README.md) 6번) | 이소정 |
| 26.10.28 | 답변 평가 prompt (`run_logs` `answer_evaluation` 노드의 `prompt_version`) | `v1`: 답변 하나를 질문의 역량 하나로 채점하는 시스템 프롬프트와 STAR → 근거 → comment → score 순서의 strict JSON 스키마, 코드 검사(인용 대조, 본인 행동, 3점 이상 조건) (`backend/app/evaluation.py`) | 점수대별 가상 답변 12개 × 3회로 고쳐 가며 정함 ([model-labs/rubric/llm-scoring](../model-labs/rubric/llm-scoring/README.md)) | 이소정 |
| 26.10.27 | 면접관 페르소나 (`run_logs` `question_persona` 노드의 `prompt_version`) | `v1`: `friendly`(실무 팀장, 부드럽게 열고 강점 먼저), `strict`(임원·인사 평가자, 본인 역할 중심, 부족한 근거 먼저). 말투만 바꾸고 내용·점수는 바꾸지 않는다 (`backend/app/persona.py`) | 질문에 바로 넣으면 내용이 일반화되고 근거가 바뀌어, 중립 생성 뒤 말투만 바꾸는 두 단계로 정함 ([model-labs/persona](../model-labs/persona/README.md)) | 이소정 |
| 26.10.27 | 이력서 구조화 prompt (`PROMPT_VERSION`) | `v1`: 이력서 텍스트를 `RESUME_SCHEMA`(학력, 경력, 프로젝트, 기술, 자격, 경력 개월 수, 요약)로 구조화하는 시스템 프롬프트와 strict JSON 스키마 (`backend/app/resume_parser.py`) | 가상 이력서로 7번 고쳐 가며 정함 ([model-labs/resume-parsing](../model-labs/resume-parsing/README.md) "실패와 수정") | 이소정 |
| 26.10.27 | 질문 생성 prompt (`run_logs` `question_generation` 노드의 `prompt_version`) | `v1`: 역량마다 메인 질문 1개, 이력서·공고 근거(`resume_basis`, `posting_basis`)를 먼저 쓰고 질문을 쓰는 시스템 프롬프트와 역량 ID별 필수 키 스키마 (`backend/app/question_generation.py`) | 가상 이력서 3개로 4번 고쳐 가며 정함 ([model-labs/question-generation](../model-labs/question-generation/README.md) "실패와 수정") | 이소정 |
| 26.10.27 | 공고 구조화 prompt (`run_logs` `posting_structuring` 노드의 `prompt_version`) | `v1`: `SYSTEM_PROMPT`와 JSON 스키마 `SCHEMA` (`backend/app/job_posting.py`), 모델 `gpt-4o-mini`, temperature 0 | 원티드 공고와 붙여넣기 텍스트를 같은 구조로 만든다. 원티드 394235와 가상 텍스트 1건으로 확인 | 박은영 (F1-3) |
| 26.10.27 | STT prompt (`run_logs` `stt` 노드의 `prompt_version`) | `v1`: 습관어가 섞인 문장 `음, 어... 그러니까 음, 저는 어, 그 프로젝트에서 음... 리더를 맡았습니다.` (`backend/app/stt.py`) | prompt가 없으면 whisper-1이 습관어를 지운다. 가상 녹음 5개 비교 결과 ([model-labs/stt-filler-prompt](../model-labs/stt-filler-prompt/README.md)) | 박은영 (F2-4) |
| 26.10.26 | LLM, STT, TTS | `gpt-4o-mini`, `whisper-1`, `tts-1`(`alloy`)로 시작 | 빠르게 프로토타입을 완성해 기준 성능을 측정하려는 선택 (PRD 7번, F0-5 PoC) | 팀 |

## 8. 결정되면 바뀌는 곳
- `backend/db/001_schema.sql`: `tags` 열과 인덱스(보류 해제 시), 로컬 모델 항목. 개발 중이라 마이그레이션 없이 고치고 `run_logs`를 다시 만든다.
- `backend/app/run_log.py`: 값 형식(`<제공처>/<모델 ID>`)을 맞춘다. 열 이름 `model`은 반영했다.
- [ARCHITECTURE.md](ARCHITECTURE.md) 4번과 `run_logs` 기록 항목: 이 문서를 링크한다.
- 프롬프트·루브릭 파일이 생기면(F1-2, F3-1, F3-4) 위치를 이 문서에 적는다.
