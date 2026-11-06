# ARCHITECTURE: 구조와 연결 설계

F0-4에서 백엔드·프론트엔드 골격만 만들었다. 아래 구조는 **제안**이며, 구현 후 실제 구조에 맞춰 갱신한다.

## 1. 기술 확정과 후보 구분

| 영역 | 상태 | 내용 |
|---|---|---|
| 서비스에 쓰는 모델 종류 | [확정] | LLM, STT, TTS. 비전(시선·자세)은 MVP에 포함해 개발한다 [확정: 10.26] (PRD 6번). PoC로 구현해 보고 추가하기로 판단했다. 계산 위치(브라우저/서버)는 [미정]. 브라우저 계산 + 요약만 서버 저장 안을 [제안: 10.28] (PRD 6번) |
| 언어·환경 | [확정] | Python, uv |
| 백엔드 프레임워크 | [확정] 26.10.22 결정 | FastAPI. 선정 이유 [제안: 10.26]: LLM·STT·TTS·PDF 처리 라이브러리가 Python에 모여 있어 같은 언어로 바로 호출한다(언어·환경 Python 확정과 맞음). 타입 힌트로 요청 값을 자동 검사한다(F0-4에서 `job`·`persona`·`mode` 허용값 검사에 사용). `/docs`에 API 문서가 자동으로 생겨 BE·FE가 같은 화면으로 확인한다. 비동기 처리라 외부 AI API 응답을 기다리는 동안 다른 요청을 받는다. Django는 MVP에 비해 무겁고, Flask는 검사·문서를 직접 만들어야 해 고르지 않았다 |
| 프론트엔드 | [확정] 26.10.20 결정 | React + Vite + TypeScript. Next.js는 SEO·서버 렌더링이 필요 없고 백엔드가 따로 있어 쓰지 않는다. 추가 선정 이유 [제안: 10.26]: React는 사용자가 가장 많아 자료가 많고, 질문 카드·버튼 같은 화면 조각을 컴포넌트로 재사용한다. Vite는 개발 서버 반영이 빠르고 설정이 거의 없다. TypeScript는 API.md 요청·응답 모양을 타입으로 적어 BE와 필드가 어긋나면 작성 중에 알려 준다(F0-4 `frontend/web/src/api/types.ts`) |
| 저장소 | [확정] 26.10.20 결정 | Supabase (Postgres, Storage) |
| 인증 | [확정] 26.10.21 결정 | 회원가입 없이 user 계정 1개로 로그인 (PRD 9번). F7 전까지는 로그인된 것으로 가정하고, 브라우저 localStorage에 저장한 임의 값을 임시 토큰으로 쓴다 [확정: 10.22] (API.md 공통). 구현 방식은 Supabase Auth [제안] |
| 채용공고 수집 | [확정] 26.10.20 결정 | 원티드 API (API 호출 테스트 완료). 실패하거나 원티드에 없는 공고는 텍스트 붙여넣기 [제안] |
| 모델 선정 방식 | [확정] 26.10.22 결정 | MVP는 LLM·STT·TTS를 1개씩 골라 바로 개발한다 (F0-5). 후보 비교 실험은 개발 이후 실험용 데이터로 한다 (F8-3) |
| LLM | [확정] 26.10.21 결정 | OpenAI API (MVP). 모델은 `gpt-4o-mini` [확정: 10.26]. 로컬 모델 비교와 파인튜닝은 확장 단계 |
| STT | [확정] 26.10.26 결정 | `whisper-1` |
| TTS | [확정] 26.10.26 결정 | `tts-1`, 음색 `alloy` |
| 배포 | [확정] 26.10.22 결정 | MVP에 포함 (PRD REQ-14). 프론트엔드는 Vercel, 백엔드는 Render (7번) |
| 운영 대시보드 | [미정] | 포함 여부 미정 (26.10.26 보류) |

## 2. 폴더 구조와 역할

| 경로 | 역할 | 상태 |
|---|---|---|
| `backend/` | API 서버: 세션 관리, 업로드, 리포트, 모델 호출·음성 지표·평가 모듈, 프롬프트. 코드는 `backend/app/`, 테스트는 `backend/tests/` | 골격 있음 (F0-4: 헬스 체크, 공통 오류 형식, 임시 토큰 인증, `POST /sessions` 목 응답) |
| `frontend/` | 프론트엔드 묶음. 하위에 `web/`, `dashboard/`를 둔다 | `web/` 있음 |
| `frontend/web/` | 사용자용 웹 화면: 면접 진행, 마이크 녹음·업로드, 피드백·리포트, 회차별·직무별 관리 페이지 | 골격 있음 (F0-4: 임시 토큰, API 클라이언트). 문답 화면 있음 (F2-3: 질문 음성 재생, 마이크 녹음 최대 2분, 무음 10초 자동 종료, 답변 업로드, 다음 질문, 세션 종료). 연습 화면 있음 (F4-2: 질문 선택, 답변별 피드백, 다시 말하기, 질문 리포트, 연습 마침. 시선 값은 F10-3). 준비 화면 `Setup.tsx`·`Ready.tsx` 있음 (F1-5: 직무 선택, 이력서 PDF 개인정보 확인, 공고 입력, 모드 선택, 준비 루틴(호흡, 마이크 음량 확인). 카메라 미리보기는 자리만 있고 F10) |
| `frontend/dashboard/` | 운영 대시보드 (사용자용 관리 페이지와 다름) | [미정] 대시보드 범위가 확정된 뒤 생성 |
| `data-analysis/` | 데이터 분석 기록과 코드 (입력 데이터, 음성 지표·평가 결과의 분포·오류 확인) | README만 있음 [제안] |
| `model-labs/` | 모델 성능 테스트와 개선 기록과 코드 (rubric 검증·보정 실험, 모델 후보 비교 실험, 프롬프트 개선 기록, 평가셋, 개선 전후 비교) | README, `rubric/`, `practice-latency-poc/`(연습 모드 속도 측정), `vision-baseline/`(영상 관찰 기준값) 등 있음 [제안] |
| `docs/` | 기획·명세·기록 | 있음 |
| `data/samples/` | 가상 샘플 데이터만 | 있음 |
| `scripts/` | 설치·유틸 스크립트 (훅 설치 등) | `setup-hooks.*` 있음 |
| `tools/` | 팀원이 개발·검증에 쓰는 도구 (서비스 코드와 실험 기록이 아닌 것) | `scoring-page/` 있음 [제안: 10.28] |

모델 호출, 음성 지표, 평가 모듈과 프롬프트는 `backend/` 안에서 구현한다 (질문 생성, STT, TTS, 지표, 평가). 평가 기준(rubric)의 원본은 [backend/app/rubric/](../backend/app/rubric/README.md)의 직무별 TOML(버전 포함)이고, backend가 평가할 때마다 이를 읽어 평가 프롬프트를 만들고 `rubric_version`을 기록한다 [제안: 10.27]. 근거 조사는 [docs/research/](research/competency-basis.md), 검증 실험은 [model-labs/rubric/](../model-labs/rubric/README.md)에 둔다. 서비스가 매번 읽는 설정을 실험 폴더에 두면 `backend/`만 배포할 때 읽지 못하기 때문이다. 하위 구성은 [미정]이며 구현을 시작할 때 정한다.

## 3. 구성요소 연결 [제안]

```mermaid
flowchart LR
    U["사용자 브라우저"] -- "이력서, 공고, 음성 업로드" --> FE["frontend"]
    FE -- "HTTP JSON" --> BE["backend"]
    BE --> R["이력서 파싱 (텍스트 PDF)"]
    BE --> W["원티드 API: 채용공고 조회"]
    BE --> LLM["LLM: 이력서·공고 구조화, 질문 생성, BARS 평가, 피드백·리포트"]
    BE --> STT["STT: 음성 → 텍스트 + 단어별 타임스탬프"]
    BE --> M["음성 지표 계산"]
    BE --> TTS["TTS: 질문 → 음성"]
    STT --> M
    BE --> DB[("Supabase: Auth, DB, Storage")]
```

연습 모드는 질문 하나를 골라 반복하며 답변마다 평가 결과를 바로 돌려주고 질문 단위 리포트를 만든다. 실전 모드는 답변별 결과를 저장했다가 마지막에 종합 리포트를 만든다 [확정: 10.26]. 평가 모듈은 두 모드가 같이 쓴다 [제안]. 답변 중 실시간 전사 표시는 하지 않고, 실시간 통신이 필요한 곳에는 WebSocket을 쓴다 [확정: 10.26]. 실시간 전사는 글자가 바뀔 때마다 갱신돼 화면 버벅임 원인이 될 수 있다는 강사 피드백이 있었다. 피드백 지연 목표는 연습 모드 4초, 실전 모드 통합 피드백 7초이며 PoC 기준 어림값이다 [확정: 10.26].

## 4. 모델별 역할과 선택 이유

| 모델·모듈 | 역할 | 선택 이유 |
|---|---|---|
| LLM | 이력서·공고 구조화(F1-2, F1-3), 역량별 맞춤 질문 생성(F1-4), BARS 평가(STAR 추출, 근거 문장 인용, F3-4), 답변별 피드백·질문 단위 리포트(F4-1), 종합 리포트(F5-1) 문장, 페르소나 말투(시스템 프롬프트 차이, F6-1) | OpenAI [확정] (PRD 7번). `gpt-4o-mini` [확정: 10.26]. 빠르게 프로토타입을 완성해 기준 성능을 측정하려는 선택<br>**공고 구조화 [제안: 10.27]**: `backend/app/job_posting.py`의 `structure_posting`이 호출하고, 호출마다 `run_logs`에 `posting_structuring` 노드 행(모델, prompt 버전, 입력 길이·해시, 항목 수, 토큰)을 남긴다. 공고 본문은 남기지 않는다. 출력 형식은 [API.md](API.md) 1번 "구조화된 공고"<br>**답변별 피드백·질문 단위 리포트 [제안: 10.30]**: `backend/app/practice_feedback.py`, `backend/app/question_report.py`. 프롬프트는 `backend/app/prompts/`의 텍스트 파일에서 읽는다. 피드백은 중립 내용을 만든 뒤 페르소나 말투만 바꾸고(`answer_feedback`, `feedback_persona` 노드), 점수·STAR 변화 문장은 코드가 저장된 값으로 쓴다. 인용, 이미 있는 내용, 리포트 빈칸은 코드로 검사한다. 근거는 [model-labs/practice-feedback](../model-labs/practice-feedback/README.md) |
| STT | 음성 답변을 텍스트와 단어별 타임스탬프로 변환 (F2-4) | `whisper-1` [확정: 10.26]. 빠르게 프로토타입을 완성해 기준 성능을 측정하려는 선택. `backend/app/stt.py`의 `transcribe`가 호출하고, 호출마다 `run_logs`에 `stt` 노드 행(모델, prompt 버전, 오디오 크기, 단어·구간 수, 버린 구간 수)을 남긴다. 오디오와 전사문은 남기지 않는다. 실험 조건과 결과는 [model-labs/stt-filler-prompt](../model-labs/stt-filler-prompt/README.md)가 원본이다.<br>**습관어 prompt [제안: 10.27]**: 습관어가 섞인 문장(`v1`, [VERSIONS.md](VERSIONS.md) 7번)을 넣는다. prompt가 없으면 습관어가 지워지고 그 시간이 이웃 단어에 붙어 휴지·말 속도가 틀어진다. 습관어만 나열한 prompt는 효과가 거의 없었고, 작게 말한 습관어는 어느 prompt로도 거의 남지 않았다.<br>**지어낸 문장 거르기 [제안: 10.27]**: whisper는 무음·잡음·짧은 녹음에 "시청해주셔서 감사합니다" 같은 문장을 지어낸다. 구간(segment)의 `no_speech_prob`가 0.3 이상이면서 `avg_logprob`가 −0.5 이하이면 그 구간의 단어를 버리고, 모든 구간이 버려지면 422 `EMPTY_SPEECH`다.<br>한 사람·한 대본·한 기기 결과라 습관어 연출 녹음(F3-2)으로 다시 확인한다 |
| TTS | 질문을 음성으로 읽기 (F2-2) | `tts-1`, 음색 `alloy` [확정: 10.26]. 빠르게 프로토타입을 완성해 기준 성능을 측정하려는 선택. `backend/app/tts.py`의 `synthesize`가 호출해 mp3를 돌려주고(API.md 2번), 호출마다 `run_logs`에 `tts` 노드 행(모델, 음색, 질문 글자 수·해시, 오디오 크기)을 남긴다. 질문 원문과 오디오는 남기지 않는다. F2-1 전에는 세션이 저장되지 않아 `session_id`를 비워 둔다. 지연 측정(질문 하나 전체 응답 중앙값 약 2초, 최대 5.09초. 94자까지는 길이와 거의 관계없음)과 미리 받기 제안은 [model-labs/tts-latency](../model-labs/tts-latency/README.md)가 원본이다 |
| 음성 지표 모듈 | 말 속도, 휴지 길이, 습관어 카운트, 음량, 톤(억양 일관성), 떨림 계산. 모델이 아니라 STT 타임스탬프와 오디오 신호로 계산한다. 계산 규칙은 아래 "음성 지표 계산 규칙" [제안] (F3-3) | [제안] |
| 영상(비전) 분석 | 웹캠으로 시선·정면 응시 등 관찰 (REQ-15). 담당 역할 `비전AI` [확정: 10.26] | PoC는 MediaPipe Face Landmarker를 브라우저에서 실행한다. 모델과 계산 위치는 [미정]<br>**[제안: 10.28]** 브라우저에서 Face Landmarker(시선: 정면 응시 비율, 이탈 횟수)와 Pose Landmarker(자세: 어깨 기울기. 상체 흔들림은 10.29에 뺐다)를 돌려 답변 하나의 요약만 답변 업로드에 함께 보낸다. 서버는 `attempts.vision`에 저장하고 점수로 바꾸지 않는다 (PRD 6번) |

선택 이유는 [model-labs/](../model-labs/README.md)의 테스트 결과를 링크해서 적는다. DB에 남기는 버전 값의 형식과 변경 이력은 [VERSIONS.md](VERSIONS.md)에 있다 [제안].

### 음성 지표 계산 규칙 [제안] (F3-3)
`backend/app/metrics.py`의 `compute_metrics`가 STT 단어별 타임스탬프(API.md `transcript.words`)와 답변 오디오로 계산한다. 결과는 API.md `metrics` 형식이고, 규칙을 바꾸면 `METRICS_VERSION`을 올린다 ([VERSIONS.md](VERSIONS.md)). 오디오 지표는 Praat(`praat-parselmouth`)로 계산한다.

| 지표 | 계산 | 상태 |
|---|---|---|
| 말 속도 `speech_rate_wpm` | 단어 수 ÷ (마지막 단어 끝 − 첫 단어 시작) × 60. 한국어 단어는 STT가 나눈 단위(대개 어절)다 | 구현 |
| 휴지 `pauses` | 이웃한 두 단어 사이 간격이 0.5초 이상이면 휴지로 센다. 개수, 합계, 최댓값 | 구현. 기준 0.5초는 [제안] |
| 습관어 `filler_words` | 문장부호와 반복 글자를 정리한 뒤(`음...`, `어어`) 단독 소리 `음, 어, 아, 으, 엄, 흠`만 센다. `그`, `이제`처럼 실제 단어로도 쓰이는 말은 뺐다 | 구현. 목록은 [제안] |
| 음량 `volume` | 약 10ms 구간별 세기(dB) 가운데 **STT가 인식한 단어 구간(앞뒤 0.05초)만** 쓴다. 단어 사이 잡음과 말이 없는 녹음의 배경 소리를 빼기 위해서다 (단어가 없으면 `null`). 단어 시간 없이 소리만 줄 때는 가장 큰 소리보다 25dB 넘게 작은 구간을 뺀다. 답변 시작부터 끝까지를 **그 답변의 중간 크기 대비 dB**로 본다: 5구간 `segments_db`, 변동 `std_db`, 흐름 `trend_db`(후반 1/3 − 전반 1/3, 음수면 끝이 작아짐) | 구현. 절대 크기는 내지 않는다 |
| 톤 `tone` | 음높이(F0, 75~500Hz)의 중앙값 `f0_median_hz`와, 중앙값 대비 반음 단위 표준편차 `f0_std_semitone`. 6반음 이상이면 `flag: "high"` | 구현. flag 기준은 임시 [제안] |
| 떨림 `tremor` | Praat local jitter `jitter_pct`(주기마다 음높이 흔들림), local shimmer `shimmer_pct`(주기마다 크기 흔들림). jitter 5% 또는 shimmer 20% 이상이면 `flag: "high"` (톤·떨림 flag 이름은 `high`로 같다) | 구현. flag 기준은 임시 [제안] |

- 음성 지표는 점수가 아니다 (내용 점수와 합산하지 않음 [확정: 10.26]). 톤·떨림은 숫자로 보여 주고, 아주 클 때만 `flag`를 붙여 피드백 문장이 언급하게 한다 [제안]. flag 기준은 녹음 최댓값의 약 1.5배로 잡은 임시값이다 (톤은 2건, 떨림은 5건: jitter 2.55~3.2%, shimmer 10.1~13.6%). 휴대폰 녹음은 자동 음량 조절과 마이크 거리 때문에 절대 dB가 달라지고, 문장 발화의 jitter·shimmer는 "아—" 발성 기준(1.04%, 3.81%, 일반 지식)보다 원래 높다. 근거: [voice-metrics 실험](../model-labs/voice-metrics/README.md)
- `whisper-1`은 기본 설정에서 `음`, `어`를 전사에서 지웠다. STT 요청에 습관어가 든 예시 문장을 `prompt`로 넣으면 남았고, 습관어 없는 녹음에서는 없는 습관어를 만들지 않았다 (녹음 2건). 이 방식을 STT 연동(F2-4)에 넣을지는 박은영과 정한다 [제안].

## 5. 구성요소 사이에서 전달되는 정보

| 구간 | 전달 정보 | 상세 |
|---|---|---|
| 프론트 → 백엔드 | 이력서(PDF), 직무, 채용공고(원티드 ID 또는 텍스트), 페르소나, 모드, 음성 파일 | API.md |
| 백엔드 → 원티드 API | 공고 ID | |
| 백엔드 → LLM | 구조화된 이력서·공고, 직무 역량 세트, 질문, 답변 텍스트, 루브릭, 음성 지표, 페르소나 프롬프트 | |
| 백엔드 → STT | 음성 파일 | |
| STT → 지표 모듈 | 단어별 타임스탬프, 음성 | 단어는 `transcribe` 결과의 `words`를 그대로 넘긴다. 음성은 Praat가 webm을 읽지 못해 `backend/app/audio.py`의 `decode_audio`가 PyAV로 모노 float 배열(−1~1, 원래 샘플링 레이트)로 풀고, 호출하는 쪽이 `parselmouth.Sound(samples, sampling_frequency=rate)`로 넘긴다 [제안: 10.27]. PyAV는 ffmpeg를 패키지에 담고 있어 서버에 ffmpeg를 따로 설치하지 않는다. 26.10.27 Render `im-ready-api`에 `feature/F2-4-stt`(`9be4a5a`)를 배포해 빌드 로그에서 `av 19.0.2`, `numpy 2.5.4` 설치와 빌드 성공을, 배포 뒤 `/health` 200을 확인했다 (박은영). 서버 시작 때 `audio.py`를 불러오지 않아 Render에서 실제 디코드는 확인하지 않았다. 가상 녹음 5개에서 ffmpeg로 만든 WAV를 읽은 경우와 음량·톤·떨림 값이 같았다(차이 음량 0.1dB, shimmer 0.11%p 이하) |
| 백엔드 → 프론트 | 질문, 음성 URL, 전사, 지표, 평가, 답변별 피드백(연습 모드), 리포트, 회차별 기록 | API.md |

## 6. 개인정보 처리
회차별 비교를 위해 기록을 저장한다 [확정: 10.21]. 기존 "세션 종료 후 이력서·음성 삭제" 원칙은 폐기했다 (PRD 9번). 저장 항목은 구조화된 이력서·공고, 질문, 답변 텍스트, 점수·근거, 음성 지표다 [확정: 10.22]. 평가 결과 저장 키는 사용자, 직무, 세션, 모드, 질문, 역량 ID, 시도 번호, 루브릭 버전, 시도 시각이다 [확정: 10.26]. 음성 원본과 이력서 원본 파일은 서비스에 보관하지 않고, 개발용 실험 이력서·음성 파일만 저장해 모델 비교 실험(F8-3)에 쓴다 [확정: 10.22]. 실험용 파일의 저장 위치는 [미정]이다. 실제 개인정보는 저장소에 커밋하지 않는다.

현재 구현: `POST /sessions`는 사용자가 확인한 이력서 텍스트(`resume_text`)를 받아 길이만 확인하고, 저장하거나 외부로 보내지 않는다 (F0-4는 PDF를 받았고 10.27에 바꿨다 [제안]). PDF는 `POST /resumes/redact`만 받는다. 임시 토큰은 브라우저가 만든 임의 값(`crypto.randomUUID()`)이라 개인정보가 아니다. 이력서 텍스트는 F1-2부터 LLM(OpenAI)으로 나간다. 보내기 전에 개인정보를 지우고 사용자가 확인한다 [제안: 10.27] (API.md 7번).
1. `backend/app/resume_parser.py`가 PDF에서 텍스트를 뽑는다 (스캔 PDF는 422 `NO_TEXT_EXTRACTED`).
2. 규칙으로 개인정보를 지운다: 이메일, 전화번호, 링크, 주민등록번호, 생년월일, 나이, 주소를 `[이메일]` 같은 표시로 바꾼다. AI는 쓰지 않는다. **이름은 지우지 않는다.** 이력서마다 위치와 형식이 달라 규칙으로 찾기 어렵다 (이소정 결정 10.27).
3. 지운 텍스트와 지운 항목을 사용자에게 보여 주고, 사용자가 확인(필요하면 수정)한 텍스트만 LLM으로 보낸다. 보내기 직전에 한 번 더 지운다.

규칙 방식이라 놓칠 수 있어 사용자 확인을 둔다. 이름은 LLM(OpenAI)으로 나가지만 구조화 JSON 스키마에 이름·연락처·주소·나이·성별 필드가 없어 저장되지 않는다. 이름까지 막으려면 사용자가 확인 화면에서 직접 고치거나, 로그인 사용자 이름을 아는 F7 이후 그 이름을 지우는 방법이 있다 [미정]. 회사명·학교명은 질문 생성에 필요해 지우지 않는다. PDF 원본은 저장하지 않는다. 구조화 JSON의 필드는 `resume_parser.py`의 `RESUME_SCHEMA`가 원본이다 (학력, 경력, 프로젝트, 기술, 자격, 경력 개월 수, 요약). 가상 이력서 결과는 [model-labs/resume-parsing/](../model-labs/resume-parsing/README.md)

공고 구조화(F1-3): 공고 본문(원티드 응답의 포지션명, 회사명, 주요업무, 자격요건, 우대사항 또는 사용자가 붙여넣은 텍스트)을 LLM(OpenAI)으로 보낸다. 개인정보는 아니지만 외부 전송이다. 원티드 응답의 복리후생, 주소, 사업자번호, 회사 태그는 보내지도 저장하지도 않는다. 원티드 본문의 LLM 전송과 가공 결과 저장은 원티드에 프로젝트 용도로 확인받고 키를 발급받은 것을 이용 허락으로 본다 (10.28, PRD 10번). `run_logs`에는 본문 대신 길이와 해시, 항목 수만 남긴다.

`service_role` 키는 백엔드 `.env`에만 두고 프론트엔드에는 넣지 않는다. 프론트엔드는 DB에 직접 접근하지 않는다(F7에서 로그인 방식이 정해지면 `anon` 키 사용 범위를 적는다). 개발 중에도 실제 이력서와 음성은 올리지 않고 가상 데이터만 쓴다.

### DB 스키마 [제안] (F0-8)
테이블 정의의 원본은 [backend/db/001_schema.sql](../backend/db/001_schema.sql)이다. 여기에는 테이블의 역할만 적는다. 열 목록은 SQL 파일을 본다. 스키마 변경은 `002_…`처럼 새 번호 파일로 추가한다.

| 테이블 | 역할 |
|---|---|
| users | 사용자. F7 전에는 임시 단일 user 1명(개발 시드 `backend/db/seeds/dev_user.sql`) |
| competencies, weakness_tags | 직무별 평가 역량과 약점 표준 키. 역량 원본은 `backend/app/rubric/*.toml`(F1-1)이고, 백엔드가 세션을 처음 만들 때 그 직무의 역량을 이 테이블에 upsert한다 [확정: 10.28, 이소정 확인. 추가 DB 작업 없음]. 약점 키 원본도 같은 TOML의 `weaknesses`이고 같은 시점에 upsert한다 [제안: 10.30]. 평가(F3-4) 뒤에 Decisions API로 그 역량의 목록에서만 골라 `attempts.weakness_tags`에 저장한다 ([실험](../model-labs/weakness-tags/README.md)) |
| sessions | 면접 한 회차. 직무, 모드, 페르소나, 구조화된 이력서·공고, 루브릭 버전, 종료 사유 |
| questions | 세션당 질문 5개 |
| attempts | 답변 시도. 저장 키 9개(사용자, 직무, 세션, 모드, 질문, 역량 ID, 시도 번호, 루브릭 버전, 시도 시각)와 전사, 단어 타임스탬프, 음성 지표, 평가, 피드백, 영상 분석(세부 항목, 저장 여부, 계산 위치 [미정])과 모델·프롬프트 버전(`llm_model`, `stt_model`, `metrics_module`, `prompt_version`, 각각 문자열 열)을 담는다. 회차별 비교는 이 테이블로 한다 |
| reports | 질문 단위·종합 리포트. 처음 만들 때 저장하고 이후엔 DB에서 읽는다 [확정: 10.26]. 만든 모델·프롬프트 버전(`llm_model`, `prompt_version`)을 별도 열에 기록한다 |
| run_logs | 노드 호출 기록(F0-9). 기록 항목은 초안 |

행 수준 보안(RLS)은 모든 테이블에 켜 두었고 정책은 없다. 백엔드가 `service_role` 키로만 접근한다. 음성·이력서 원본 파일 열은 없다. 적용은 `backend/db/apply_schema.py`로 하며 `.env`의 `SUPABASE_DB_URL`이 필요하다.

API 필드 이름과 DB 열 이름이 다른 곳은 백엔드가 읽고 쓸 때 바꿔 준다. 응답 필드의 원본은 API.md다.

| API.md 응답 | DB |
|---|---|
| `session_id` | `sessions.id` |
| `questions[].id` | `questions.id` |
| `answer_id` | `attempts.id` |
| `attempt` | `attempts.attempt_no` |
| `transcript.text`, `transcript.words` | `attempts.transcript_text`, `attempts.transcript_words` |
| `evaluation.star`, `evaluation.competency` | `attempts.evaluation`(jsonb) 안의 `star`, `competency` |
| `evaluation.competency.competency_id` | `attempts.competency_id` 열 (`evaluation` jsonb 안에는 없다) |
| `GET /history`의 `competency_scores` | 열이 아니다. `attempts`의 `competency_id`, `score`를 모아 계산한다 |
| `attempted_at`, `rubric_version`, `started_at` | 같은 이름의 열 (`attempts`, `sessions`) |

### run_logs 기록 항목 [제안] (F0-9)
노드 호출마다 `backend/app/run_log.py`의 `log_node`로 감싸 시작에 행을 만들고 종료에 결과를 채운다. 실패와 타임아웃도 남기고, 로그를 쓰다 실패해도 노드 실행은 막지 않는다. 기준은 10.23 회의록 부록 "로깅 항목 검토"이며 팀 합의 전이다.

| 열 | 내용 |
|---|---|
| `node` | 노드 이름 (예: stt, posting_structuring, metrics, llm_evaluation, llm_feedback, tts, question_generation) |
| `user_id`, `session_id`, `attempt_id` | 어느 사용자·회차·시도의 호출인지. 세션 전에 도는 노드는 비워 둔다. 답변의 `stt`·`answer_evaluation`은 시도가 STT·평가 성공 뒤에 저장되므로, 시도를 저장한 직후 `attempt_id`를 채운다(`run_log.collect_run_ids`·`link_attempt`, 26.10.29). 실패한 답변은 시도가 없어 비어 있다 |
| `model`, `prompt_version` | 노드가 쓴 모델(LLM, STT, TTS 모두. 역할은 `node`로 구분)과 프롬프트 버전. 값 형식은 [VERSIONS.md](VERSIONS.md) |
| `status` | `running`, `success`, `failed`, `timeout` |
| `started_at`, `ended_at`, `duration_ms` | 시작·종료 시각과 소요시간 |
| `input_summary`, `output_summary` | 원문이 아니라 요약(길이, 해시, 개수). 실제 개인정보와 API 키는 남기지 않는다 |
| `tokens` | `{ prompt_tokens, completion_tokens, total_tokens, cached_tokens }` |
| `error` | 실패·타임아웃 때 `예외이름: 메시지` (500자까지). 바깥의 `asyncio.timeout()`·`wait_for()`가 노드를 취소하면 상태는 `timeout`, 오류는 `CancelledError` |

부록의 나머지 후보(재시도 이력, 호출 위치, 비용, 사용자 행동 등)는 해당 기능을 만들 때 정한다 [미정]. 지금은 필요해지면 `input_summary`, `output_summary` JSON에 임시로 넣는다.

## 7. 배포 플랫폼: 프론트엔드 Vercel, 백엔드 Render
배포는 MVP에 포함한다 [확정: 10.21]. 프론트엔드는 Vercel, 백엔드는 Render에 배포한다 [확정: 10.22]. 환경 구성은 F9-1에서 하고 설정을 이 절에 기록한다. Render의 제한(요청 크기, 실행 시간, 요금제)은 아직 조사하지 않았다.

### Vercel 조사 [조사일 26.10.20]
아래는 백엔드 위치를 정하기 전에 Vercel 공식 문서(26.08 갱신)와 검색으로 확인한 내용이다. 백엔드는 Render로 정해 FastAPI·업로드 관련 항목은 참고용이다. 실제로 배포하기 전에 최신 문서와 요금제를 다시 확인한다.

| 항목 | 확인한 내용 | 우리 서비스에 미치는 영향 |
|---|---|---|
| FastAPI | 제로 설정으로 배포할 수 있다. `app` 인스턴스가 있는 진입점 파일을 찾고, `pyproject.toml`의 `tool.vercel.entrypoint`로 지정할 수도 있다. 앱 전체가 Vercel Function 하나가 된다 | 가능 |
| 프론트엔드 | FastAPI가 `app.frontend()`로 빌드 결과를 CDN에 올릴 수 있고, 프론트를 별도 프로젝트로 분리할 수도 있다. React+Vite 지원은 이번에 문서로 확인하지 못했다 | 분리 배포가 현실적 [제안] |
| 요청·응답 크기 | 4.5MB 제한이고 넘으면 413 오류 | 음성·PDF 업로드가 걸린다. 압축 포맷은 대체로 들어가지만 WAV는 넘을 수 있다(일반 지식, 녹음 포맷 [미정]). 우회 방법은 Vercel 문서에 별도 안내가 있다. 브라우저가 Supabase Storage에 직접 올리는 방식으로 줄일 가능성이 있으나 확인 전이다 |
| 실행 시간 | Hobby 최대 300초, Pro 최대 800초(1800초는 beta). I/O 대기는 CPU 과금에 포함되지 않는다 | 답변 1건의 STT와 LLM 호출은 보통 이 안에 들어갈 것으로 본다(추정) |
| 메모리·번들 | Hobby 2GB, Pro 최대 4GB. Python 번들은 500MB(large functions beta는 5GB) | 음성 처리 라이브러리 크기에 따라 확인 |
| 저장소 | 문서에 지속 저장 언급이 없다. 문서 예시는 지속 데이터에 외부 Postgres(Neon)를 쓴다 | Supabase(외부 Postgres)를 쓰기로 해서 이 문제는 피한다. 일반적으로 Vercel 함수는 상태를 유지하지 않아 파일 기반 SQLite는 맞지 않는다. Supabase의 제한은 아직 조사하지 않았다 |
| 오디오 처리 | 확인하지 못함 | ffmpeg 같은 바이너리가 필요한 음량 지표 계산이 배포 환경에서 가능한지 별도 확인이 필요하다(추정) |
| uv | 공식 FastAPI 문서에서 uv와 pyproject 기반 설치 지원을 확인하지 못함 | 확인 필요 |
| 서브도메인 | 프로젝트 Settings의 Domains에서 apex 도메인과 서브도메인을 추가한다. 도메인 하나는 프로젝트 하나에만 연결된다. 모노레포는 앱마다 Vercel 프로젝트를 만들고 Root Directory를 지정해 서브도메인을 나누는 방식이 쓰인다(서드파티 가이드) | 메인 앱과 대시보드를 서로 다른 서브도메인으로 분리할 수 있다. 소유한 도메인과 DNS 설정이 필요하다 |
| 요금제 | Hobby는 개인·비상업 용도로 제한되고, 상업 사용과 팀 협업은 Pro가 필요하다. Hobby의 좌석 수와 Pro 가격은 공식 확인을 못 했다 | 팀이 함께 배포하려면 플랜과 정책을 먼저 확인한다 |

출처
- [Vercel Functions Limits](https://vercel.com/docs/functions/limitations)
- [Deploy a FastAPI app on Vercel](https://vercel.com/docs/frameworks/backend/fastapi)
- [Add a domain (Vercel)](https://vercel.com/docs/domains/working-with-domains/add-a-domain)
- [Vercel Hobby plan](https://vercel.com/docs/plans/hobby), [Fair use guidelines](https://vercel.com/docs/limits/fair-use-guidelines)
- [모노레포를 서브도메인으로 배포 (DEV Community, 서드파티)](https://dev.to/jdtjenkins/how-to-deploy-a-monorepo-to-different-subdomains-on-vercel-2chn)
