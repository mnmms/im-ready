# frontend

웹 화면과 마이크 녹음. React + Vite + TypeScript [확정, 26.10.20 결정].

| 폴더 | 설명 | 상태 |
|---|---|---|
| `web/` | 사용자용 웹 화면 | 골격 있음 (F0-4), 문답 화면 기능 (F2-3) |
| `dashboard/` | 운영 대시보드 (사용자용 회차별 관리 페이지는 `web/`) | [미정] 대시보드 범위 확정 후 |

Vite는 `VITE_`로 시작하는 환경 변수를 브라우저 코드에 그대로 노출한다. Supabase `service_role` 키는 절대 프론트엔드에 넣지 않는다.

## web/
| 경로 | 설명 |
|---|---|
| `src/api/types.ts` | API.md 요청·응답 타입 (세션 생성, 세션 종료 사유) |
| `src/api/token.ts` | 임시 토큰. localStorage `imready.token`에 임의 값을 저장하고, 저장이 막힌 브라우저에서는 메모리에 둔다 |
| `src/Setup.tsx` | 준비 화면 (F1-5): 직무 선택, 이력서 PDF → `POST /resumes/redact` 결과 확인·수정, 공고(원티드 링크 또는 텍스트), 모드 선택. 페르소나는 F6-2 전까지 `friendly` 고정 |
| `src/Ready.tsx` | 준비 루틴 (F1-5, 캔버스 3번): 호흡 안내(4초씩 3회), 마이크 음량 확인(문장을 읽고 1.5초 조용하면 끝, 최대 10초. 목소리 크기 안내. 기준값은 `silence.ts`의 `VOICE_RMS`와 `Ready.tsx`의 `QUIET_RMS`), 카메라 미리보기 자리(F10에서 연결). 이 화면이 열릴 때 `App.tsx`가 `POST /sessions`를 보내 질문 생성 시간을 루틴 뒤에 숨긴다 |
| `src/api/client.ts` | API 호출: 이력서 개인정보 지우기, 세션 생성, 질문 음성, 답변 업로드, 세션 종료. `VITE_USE_MOCK=true`면 `src/api/mock.ts`의 목 데이터를 돌려주고 나머지 호출은 바로 성공한다 |
| `src/Interview.tsx` | 문답 화면 (F2-3): 질문 음성 재생, 마이크 녹음(최대 2분), 답변 업로드, 다음 질문, 마지막 질문 뒤 세션 종료. 업로드 실패 시 다시 올리기·다시 녹음 |
| `src/silence.ts` | 무음 10초 감지 (PRD 3번). 말한 뒤 10초 침묵이면 답변을 끝내고, 한 번도 말하지 않았으면 다시 녹음하게 한다. 기준값 근거는 [model-labs/f2-3-qa-screen-check](../model-labs/f2-3-qa-screen-check/README.md) 4번 |
| `src/index.css` | 디자인 토큰(색, 글꼴, 모서리)과 공통 스타일 |

환경 변수 (`web/.env.example`을 `web/.env`로 복사): `VITE_API_BASE_URL`(백엔드 주소), `VITE_USE_MOCK`(`true`면 백엔드 없이 목 데이터).

### 화면 디자인
디자인 원본은 "I'm Ready 디자인 리뉴얼" 캔버스다 (https://claude.ai/code/artifact/6c62bb6c-d3c9-4caa-b94e-e7f74dd9507d). F0-4는 색·글꼴(Noto Sans KR)·상단 메뉴만 옮겼다. 화면별 구현 담당:

| 캔버스 화면 | 태스크 |
|---|---|
| 1. 서류 업로드, 2. 면접 설정, 3. 준비 루틴 | F1-5 (페르소나 선택은 F6-2, 준비 루틴의 카메라 미리보기는 F10, 마이크 톤 그래프는 F3-3 톤 방식 확정 뒤) |
| 4-A. 연습용 질문·답변, 4-B. 실전용 연속 진행 | F4-2(4-A), F5-2(4-B). F2-3은 이 화면들이 쓰는 기능(질문 재생, 녹음·업로드, 다음 질문)만 맡고 디자인은 적용하지 않는다 (26.10.28 박은영 판단) |
| 4-A. 즉시 피드백 | F4-2 |
| 5. 면접 종료·분석 중, 6. 종합 리포트 | F5-2 |
| 7. 기록 관리, 8. 개선 결과 확인 | F7-2 |
