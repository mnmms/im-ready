# frontend

웹 화면과 마이크 녹음. React + Vite + TypeScript [확정, 26.10.20 결정].

| 폴더 | 설명 | 상태 |
|---|---|---|
| `web/` | 사용자용 웹 화면 | 골격 있음 (F0-4) |
| `dashboard/` | 운영 대시보드 (사용자용 회차별 관리 페이지는 `web/`) | [미정] 대시보드 범위 확정 후 |

Vite는 `VITE_`로 시작하는 환경 변수를 브라우저 코드에 그대로 노출한다. Supabase `service_role` 키는 절대 프론트엔드에 넣지 않는다.

## web/
| 경로 | 설명 |
|---|---|
| `src/api/types.ts` | API.md 요청·응답 타입 (지금은 `POST /sessions`만) |
| `src/api/token.ts` | 임시 토큰. localStorage `imready.token`에 임의 값을 저장하고, 저장이 막힌 브라우저에서는 메모리에 둔다 |
| `src/api/client.ts` | API 호출. `VITE_USE_MOCK=true`면 `src/api/mock.ts`의 목 데이터를 돌려준다 |
| `src/index.css` | 디자인 토큰(색, 글꼴, 모서리)과 공통 스타일 |

환경 변수 (`web/.env.example`을 `web/.env`로 복사): `VITE_API_BASE_URL`(백엔드 주소), `VITE_USE_MOCK`(`true`면 백엔드 없이 목 데이터).

### 화면 디자인
디자인 원본은 "I'm Ready 화면 (구현 기준)" 캔버스다 (https://claude.ai/artifact/St7UvJ4bvDjz5xaEEz49se). 이 브랜치의 화면을 옮긴 뒤 캔버스에서 고친 내용(26.10.29: 지표 표기, 버튼, 즉시 피드백 모달, 준비 5단계)을 다시 코드에 반영했다. 이전 원본은 "I'm Ready 디자인 리뉴얼" 캔버스(https://claude.ai/code/artifact/6c62bb6c-d3c9-4caa-b94e-e7f74dd9507d)다. 화면별 구현 담당:

| 캔버스 화면 | 태스크 |
|---|---|
| 1. 서류 업로드, 2. 면접 설정, 3-A~3-E. 환경 체크·문장 읽기·다시 시도 안내·정면 맞추기·면접 준비 중 | F1-5 (페르소나 선택은 F6-2) |
| 4-A. 연습용 질문·답변, 4-B. 실전용 연속 진행 | F2-3, F4-2, F5-2 |
| 4-A. 즉시 피드백 (연습 화면 위 모달), 질문 리포트, 연습 마침 | F4-2 |
| 5. 면접 종료·분석 중, 6. 종합 리포트 | F5-2 |
| 7. 기록 관리, 8. 개선 결과 확인 | F7-2 |
| 0. 로그인 | F7-1 |
| 9. 예외·실패 상태 | 각 화면 태스크(F1-5, F2-3, F4-2)에서 해당 화면 안에 표시 |

글씨·간격·모서리·면·상태 규칙은 [DESIGN_SYSTEM.md](DESIGN_SYSTEM.md)에 있다.

### 화면 뼈대 (레이아웃만, 데이터는 가짜)
`src/screens/`에 캔버스 전체 화면(18개)이 정적 레이아웃으로 있다. 주소는 해시 라우트(`#/setup`, `#/prepare/speak` 등, `src/screens/index.ts`)다. 화면 사이에서 같이 쓰는 조각은 `src/components/`에 있다(`Layout.tsx` 머리글·제목·칩, `Prep.tsx` 준비 단계 머리글·음량 막대·준비 모달, `Interview.tsx` 면접 영상·질문 카드). 1440×900에서는 종합 리포트를 빼고 스크롤 없이 한 화면에 보인다(`.screen` 레이아웃, DESIGN_SYSTEM.md 11번). 가짜 데이터는 캔버스 샘플값이고, 아직 연결하지 않은 기능은 `Placeholder`(점선 상자)나 `TODO(태스크 ID)` 주석으로 자리만 잡아 두었다. 기능을 붙이는 시점은 위 표의 태스크가 정한다.

화면 골격(F0-10): 첫 화면(`#/upload`)에서 흐름 순서대로 모든 화면에 이동할 수 있다. 면접 설정에서 고른 모드(`src/flow.ts`, sessionStorage `imready.mode`)에 따라 "면접 준비 중" 끝의 "면접 시작"이 연습(`#/practice`) 또는 실전(`#/real`)으로 간다. 화면마다 머리글에 "시안 화면 · <태스크>에서 구현" 표시와 예외 상태 화면(`#/errors`) 링크가 있다. 화면별 태스크는 `src/tasks.ts`가 원본이고, 화면이 실제로 동작하게 되면 그 화면의 항목을 지운다. 이미 만든 준비(F1-5)·문답(F2-3) 화면 연결은 두 PR 병합 뒤에 한다. 붙일 때 해당 `TODO(...)`를 지운다 (`grep -rn "TODO(F4-2)" src`).
