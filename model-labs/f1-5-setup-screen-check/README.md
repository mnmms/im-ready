# 준비 화면 동작 확인 실험 (F1-5)

## 목적
F1-5 완료 조건 "목 데이터와 실제 API로 동작"을 확인한다. 준비 화면(`frontend/web/src/Setup.tsx`)이 직무 선택, 이력서 PDF 개인정보 확인([API.md](../../docs/API.md) 7-1), 공고 입력(원티드 링크 또는 텍스트, 1번), 모드 선택을 거쳐 `POST /sessions`로 질문 5개를 받아 표시하는지 본다. 관련 요구사항: [PRD](../../docs/PRD.md) REQ-01, REQ-08. 결과는 F1-6(F1 검수)에서 준비 화면 통과 여부 판단에 쓴다.

## 입력
- 이력서: 가상 이력서 [data/samples/resume_03_data_scientist.md](../../data/samples/resume_03_data_scientist.md)를 `model-labs/resume-parsing/run.py`의 `make_pdf`로 PDF(1개)로 만들었다. PDF는 에이전트 임시 폴더에 두고 커밋하지 않았다 (같은 원본에서 다시 만들 수 있다)
- 가상 연락처 이력서: 같은 원본 맨 위에 가짜 전화번호·이메일·생년월일·나이·주소·링크 6개를 붙여 [make_pdf.py](make_pdf.py)로 만든 PDF. 값은 모두 지어낸 것이다 (`example.com`, `010-1234-5678` 등). PDF는 커밋하지 않았다
- 공고: 원티드 경로는 없는 공고 번호 `999999999`, 텍스트 경로는 직접 쓴 가상 공고 한 줄 (데이터 사이언티스트, 112자)
- 결과 파일은 없다. 확인 내용은 이 노트에만 적는다

## 방법
- 날짜: 26.10.28. 환경: 박은영 PC(Windows), 에이전트(Claude Code)가 데스크톱 앱 내장 브라우저(Chromium)로 조작. #38 위로 옮긴 뒤에는 박은영이 같은 브라우저에서 직접 조작해 확인했다
- 백엔드: 이 브랜치(master e221113 기준)를 `uv run uvicorn`으로 실행, 개발용 Supabase와 OpenAI·원티드 실제 호출
- 프론트: `VITE_USE_MOCK=false`로 `vite` 개발 서버
- 내장 브라우저에 파일 선택 도구가 없어, PDF를 개발 서버 `public/`에 잠시 두고 페이지 스크립트로 파일 입력에 넣었다 (확인 뒤 지움). 그 외 클릭·입력은 실제 화면 조작
- 목 모드는 `App.test.tsx`(vitest, jsdom)로 확인했다

## 실패와 수정
1. **테스트 사이에 화면이 남음**: 두 번째 화면 테스트에서 "PDF 파일" 라벨이 2개 찾아져 실패 → vitest 전역 설정이 없어 Testing Library 자동 정리가 돌지 않았다. `afterEach`에 `cleanup()`을 넣음 → 통과
2. **`toBeDisabled` 없음**: jest-dom이 설치돼 있지 않음 → 의존성을 추가하지 않고 `button.disabled` 값으로 검사 → 통과

## 결과 (26.10.28, 각 1회)

| 경우 | 결과 |
|---|---|
| 목 모드: 업로드 → 텍스트 공고 → 면접 시작 | 문답 화면 첫 질문 `1 / 5` 표시, 5문항 끝까지 진행 (`npm test`, #38 위로 옮긴 뒤) |
| 목 모드: 준비 루틴 (준비 루틴 추가 뒤) | 설정 칩·카메라 자리 표시, "루틴 건너뛰고 바로 시작"으로 문답 화면, "나가기" 뒤 입력한 이력서 유지, 마이크 거부 시 권한 안내 (`npm test` 23개) |
| 목 모드: 이력서 텍스트를 20자 미만으로 고침 | "다음: 면접 설정" 비활성 (`npm test`) |
| 실제 API: PDF 업로드 | `POST /resumes/redact` 200, 텍스트 929자가 편집 칸에 들어감, 지운 개인정보 0개 |
| 실제 API: 없는 원티드 번호로 면접 시작 (준비 루틴 추가 전) | `POST /sessions` 502, 화면에 "원티드 공고를 가져오지 못했습니다. 공고 내용을 직접 붙여넣어 주세요." |
| 실제 API: "서류 다시 올리기" → 데이터 사이언티스트, 텍스트 공고, 실전용 | 이력서 텍스트·입력값 유지, `POST /sessions` 201, 질문 5개 표시 (#38 위로 옮기기 전, 질문 목록 화면). DB 세션 `7ed2ef81`: `data_scientist`, `real`, `friendly`, `text`, 질문 5개 |
| 실제 API: 가상 연락처 이력서 (curl) | `POST /resumes/redact` 200, 넣은 6개가 모두 `removed`에 나오고 텍스트에서 `[전화번호]`, `[이메일]`, `[생년월일]`, `[나이]`, `[주소]`, `[링크]`로 바뀜. 이름은 규칙대로 남음 (API.md 7-1) |
| 실제 API: #38 위로 옮긴 뒤 화면 (박은영 직접) | 가상 연락처 이력서로 준비 화면부터 진행, 정상 동작 확인 (박은영 보고. 단계별 세부 관찰은 기록하지 않았다) |
| 375px 폭 | 가로 스크롤 없음 (`scrollWidth` 375), 직무 선택지가 한 줄에 하나 |

- 세션 생성 중에는 "질문 만드는 중…" 버튼 문구와 안내 한 줄이 보였다. 응답 시간은 재지 않았다 (확인 시점 사이에 20초를 기다려서 화면 기준 시간은 정확하지 않다)

## 남은 문제
- 원티드 성공 경로(실제 공고 ID)는 화면에서 확인하지 않았다. 백엔드는 F2-1 스모크에서 원티드 394235로 확인됐다 ([CHECKLIST](../../docs/CHECKLIST.md) 세션 저장)
- 스캔 PDF(`NO_TEXT_EXTRACTED`), PDF가 아닌 파일(`INVALID_FILE`), 20,000자 초과(`truncated`) 화면 문구는 실제 API로 확인하지 않았다. 서버 오류 문구를 그대로 보여 주는 동작은 `client.test.ts`로 확인했다
- 크롬 외 브라우저, 키보드만으로 조작은 확인하지 않았다
- 캔버스 3번 "준비 루틴"은 호흡 안내와 마이크 음량 확인만 만들었다. 카메라 미리보기는 자리만 두었고(F10 [제안: 10.28]), 시안의 목소리 높낮이 그래프는 톤 계산 방식이 [미정](PRD 10.26 보류, F3-3)이라 넣지 않았다
- 마이크 음량 확인의 기준값은 F2-3에서 한 PC로 잰 `VOICE_RMS` 0.01을 그대로 쓴다
- 캔버스 1번의 "이력서에서 찾은 경험·기술" 칩과 원티드 "불러오기" 미리보기는 만들지 않았다. 각각 `POST /resumes/structure` LLM 호출과 공고 미리보기 API가 더 필요하고, 세션 생성 때 서버가 같은 구조화를 다시 한다

## 결론
- [제안: 10.28] 준비 화면은 서류 업로드 → 면접 설정 → 준비 루틴 세 단계다. 준비 루틴이 열릴 때 세션을 만들어(`POST /sessions` 10~20초) 루틴 동안 질문을 준비하고, 질문이 준비되기 전에는 시작 버튼이 꺼져 있다 (이소정 확인)
- [제안: 10.28] 페르소나는 F6-2 전까지 `friendly`로 보낸다. 선택 화면은 F6-2에서 면접 설정 단계에 붙인다
- 이 작업은 F2-3(#38) 브랜치 위에 쌓았다. 세션이 만들어지면 문답 화면(`Interview`)으로 넘어간다. #38이 먼저 병합돼야 한다

## 다시 실행
저장소 루트 기준. 루트 `.env`에 `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`, `SUPABASE_DB_URL`, `LLM_API_KEY`(또는 `OPENAI_API_KEY`), `WANTED_CLIENT_ID`, `WANTED_CLIENT_SECRET`가 필요하다. 워크트리에는 `.env`가 없으므로 `--env-file`로 원래 저장소의 `.env`를 가리킨다.

```bash
uv run uvicorn app.main:app --app-dir backend --env-file .env
```

```bash
cd frontend/web && npm install && npm test
```

```bash
cd frontend/web && VITE_USE_MOCK=false npx vite
```

- 세션 1개당 OpenAI 호출은 이력서·공고 구조화, 질문 생성, 페르소나 변환이다. 에이전트 확인은 세션 생성 2회(502 1회, 201 1회). 박은영 직접 확인분은 세지 않았다
- 가상 연락처 이력서 PDF: `uv run --group model-labs python model-labs/f1-5-setup-screen-check/make_pdf.py data/samples/resume_03_data_scientist.md <출력.pdf>` (API 호출 없음, 맑은 고딕 글꼴 필요)
- 연락처 없는 가상 이력서 PDF는 `model-labs/resume-parsing/run.py`의 `make_pdf`로 만든다. 이 파일은 불러오기만 해도 `main()`이 돌아 가상 이력서 3개를 LLM으로 구조화하고 `results/`를 덮어쓴다. 이번에도 그렇게 돼서 `results/`는 git으로 되돌렸다
