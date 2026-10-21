# ARCHITECTURE: 구조와 연결 설계

현재 코드가 없다. 아래 구조는 **제안**이며, 구현 후 실제 구조에 맞춰 갱신한다.

## 1. 기술 확정과 후보 구분

| 영역 | 상태 | 내용 |
|---|---|---|
| 서비스에 쓰는 모델 종류 | [확정] | LLM, STT, TTS |
| 언어·환경 | [확정] | Python, uv |
| 백엔드 프레임워크 | [제안] | FastAPI (후보: Spring Boot, NestJS) |
| 프론트엔드 | [확정] 2026-10-20 결정 | React + Vite + TypeScript. Next.js는 SEO·서버 렌더링이 필요 없고 백엔드가 따로 있어 쓰지 않는다 |
| 저장소 | [확정] 2026-10-20 결정 | Supabase (Postgres, Storage). 이력서·음성 파일을 세션 종료 후 삭제하는 방법은 [미정] |
| STT 후보 | [미정] | 한국어 샘플로 후보 2개를 비교한 뒤 선택 (D1-3) |
| LLM, TTS 업체 | [미정] | |
| 배포·운영 | [미정] | Vercel 검토 중 (7번). 배포 포함 여부도 미정 (PRD 6번) |

## 2. 폴더 구조와 역할

| 경로 | 역할 | 상태 |
|---|---|---|
| `backend/` | API 서버: 세션 관리, 업로드, 리포트, 모델 호출·음성 지표·평가 모듈, 프롬프트 | 폴더만 있음 [제안] |
| `frontend/` | 프론트엔드 묶음. 하위에 `web/`, `dashboard/`를 둔다 | 폴더만 있음 [제안] |
| `frontend/web/` | 사용자용 웹 화면, 마이크 녹음·업로드 | 생성 예정 (W1-1) [제안] |
| `frontend/dashboard/` | 운영 대시보드 | [미정] 배포·대시보드 범위가 확정된 뒤 생성 |
| `data-analysis/` | 데이터 분석 기록과 코드 (입력 데이터, 음성 지표·평가 결과의 분포·오류 확인) | README만 있음 [제안] |
| `model-test/` | 모델 성능 테스트와 개선 기록과 코드 (rubric 원본과 보정, STT 후보 비교, 프롬프트 개선 기록, 평가셋, 개선 전후 비교) | README와 `rubric/` 있음 [제안] |
| `docs/` | 기획·명세·기록 | 있음 |
| `data/samples/` | 가상 샘플 데이터만 | 있음 |
| `scripts/` | 설치·유틸 스크립트 (훅 설치 등) | `setup-hooks.*` 있음 |

모델 호출, 음성 지표, 평가 모듈과 프롬프트는 `backend/` 안에서 구현한다 (질문 생성, STT, TTS, 지표, 평가). 평가 기준(rubric)의 원본은 [model-test/rubric/](../model-test/rubric/README.md)이고, backend가 이를 읽어 평가 프롬프트를 만든다. 하위 구성은 [미정]이며 구현을 시작할 때 정한다.

## 3. 구성요소 연결 [제안]

```mermaid
flowchart LR
    U["사용자 브라우저"] -- "이력서, 음성 업로드" --> FE["frontend"]
    FE -- "HTTP JSON" --> BE["backend"]
    BE --> R["이력서 텍스트 추출"]
    BE --> LLM["LLM: 질문 생성, 평가, 꼬리질문"]
    BE --> STT["STT: 음성 → 텍스트 + 단어별 타임스탬프"]
    BE --> M["음성 지표 계산"]
    BE --> TTS["TTS: 질문 → 음성"]
    STT --> M
    BE --> DB[("Supabase: DB, Storage")]
```

## 4. 모델별 역할과 선택 이유

| 모델·모듈 | 역할 | 선택 이유 |
|---|---|---|
| LLM | 질문 생성, rubric 평가, 꼬리질문, 페르소나 말투(시스템 프롬프트 차이) | [미정] 업체 선택 전 |
| STT | 음성 답변을 텍스트와 단어별 타임스탬프로 변환 | [미정] 후보 비교 후 기록 |
| TTS | 질문을 음성으로 읽기 | [미정] |
| 음성 지표 모듈 | 말 속도, 휴지 길이, 습관어 카운트, 음량 계산. 모델이 아니라 STT 타임스탬프와 오디오 신호로 계산한다 | [제안] |

선택 이유는 [model-test/](../model-test/README.md)의 테스트 결과를 링크해서 적는다.

## 5. 구성요소 사이에서 전달되는 정보

| 구간 | 전달 정보 | 상세 |
|---|---|---|
| 프론트 → 백엔드 | 이력서 PDF, 페르소나, 음성 파일 | API.md |
| 백엔드 → LLM | 이력서 텍스트, 질문, 답변 텍스트, 페르소나 프롬프트 | |
| 백엔드 → STT | 음성 파일 | |
| STT → 지표 모듈 | 단어별 타임스탬프, 음성 | |
| 백엔드 → 프론트 | 질문, 음성 URL, 전사, 지표, 평가, 꼬리질문, 리포트 | API.md |

## 6. 개인정보 처리 [제안]
이력서와 음성은 세션 종료 후 삭제한다. 서버에 남기는 건 필요한 최소한으로 하며, 실제 개인정보는 저장소에 커밋하지 않는다.

Supabase를 쓰면 이력서와 음성이 클라우드에 올라가므로 삭제 방법(Storage 파일 삭제 시점, 자동 삭제 여부)을 정해야 한다 [미정]. `service_role` 키는 백엔드 `.env`에만 두고 프론트엔드에는 넣지 않는다. 프론트엔드는 공개용 `anon` 키와 행 수준 보안(RLS)으로만 접근한다. 개발 중에도 실제 이력서와 음성은 올리지 않고 가상 데이터만 쓴다.

## 7. 배포·운영 후보: Vercel 조사 [미정, 조사일 2026-10-20]
배포는 현재 범위 제외 [확정]이고 포함 여부는 PRD 6번에서 논의 중이다. 아래는 Vercel 공식 문서(2026-08 갱신)와 검색으로 확인한 내용이다. 실제로 배포하기 전에 최신 문서와 요금제를 다시 확인한다.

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
