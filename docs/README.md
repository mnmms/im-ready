# 문서 안내

서비스명: **i'm ready** [확정: 10.22]

표기: **[확정]** 팀이 정한 것 · **[제안]** 제안만 있고 합의 전 · **[미정]** 아직 정하지 않은 것

## 문서 목록

| 문서 | 목적 |
|---|---|
| [CHECKLIST.md](CHECKLIST.md) | 문서 준비와 확인 상태 (파일 생성, 내용 작성, 팀 확인을 구분) |
| [PRD.md](PRD.md) | 서비스 기획, 플로우, 요구사항(REQ), 범위 |
| [ARCHITECTURE.md](ARCHITECTURE.md) | 폴더 구조, 화면·서버·모델 연결, 모델별 역할 |
| [API.md](API.md) | 요청·응답과 데이터 연결 약속 |
| [VERSIONS.md](VERSIONS.md) | 모델·프롬프트·루브릭 버전 기록 방식과 변경 이력 [제안] |
| [COLLABORATION.md](COLLABORATION.md) | 협업·코드 작성·검토·커밋 규칙 |
| [TEAM_BOARD.md](TEAM_BOARD.md) | 팀원의 작업·진행·검토 현황 (보드 스냅샷, 원본은 artiboard 보드) |
| board-history/ | 날짜별 보드 변경 기록 (첫 스냅샷 때 생성) |
| [PROJECT_REPORT.md](PROJECT_REPORT.md) | 프로젝트 관리, 일일 진행, 피드백, 회고 |
| [meetings/](meetings/README.md) | 실제 회의의 결정과 반영 기록 |
| [feedback/](feedback/) | 강사 피드백 상세 (양식과 절차는 [meetings/README.md](meetings/README.md), 반영 상태는 PROJECT_REPORT 6번 표) |
| [backend/app/rubric/](../backend/app/rubric/README.md) | 평가 기준(BARS 루브릭) 원본. 직무별 TOML, 버전 포함. backend가 평가 때마다 읽는다 (PRD REQ-04·REQ-13) [제안: 10.27] |
| [research/](research/competency-basis.md) | 역량 근거 조사 (NCS, 원티드 공고) |
| [research/interview-services.md](research/interview-services.md) | 기존 면접 연습 서비스 3개 비교와 차별점 점검 (P-1) |
| [PRESENTATION.md](PRESENTATION.md) | 최종 발표 슬라이드에 쓸 소재와 원본 링크, 발표 전 확인할 것 (P-2) |
| [model-labs/rubric/](../model-labs/rubric/README.md) | 평가 기준 검증·보정 실험 (사람 채점 대 AI 채점) |
| [understanding/](understanding/README.md) | 선택. 프로젝트·기능 이해를 돕는 설명 자료와 머리말 양식. 설명 자료 2건 (작업판과 산출물 연결 방식, 프로젝트 구조) |

## 작업별로 먼저 볼 문서

| 하려는 일 | 먼저 볼 문서 |
|---|---|
| 무엇을 만드는지 파악 | PRD.md |
| 코드 위치, 구성요소 연결 파악 | ARCHITECTURE.md |
| BE·FE·LLM·음성AI 사이 데이터 주고받기 | API.md |
| 브랜치, 커밋, 검토 방식 | COLLABORATION.md |
| 내 작업과 선행 작업 확인 | 보드 (링크와 최신 스냅샷은 TEAM_BOARD.md) |
| 회의에서 무엇이 결정됐는지 | meetings/ |
| 강사 피드백 내용과 반영 상태 | feedback/, PROJECT_REPORT.md 6번 |
| 문서 준비 상태 확인 | CHECKLIST.md |
| 상대 작업·기능 이해, 교차 설명 | understanding/ |
| 발표 슬라이드 준비 | PRESENTATION.md |

## 관리 원칙
- 같은 정보의 원본은 한 곳에만 둔다. 다른 문서에서는 링크로 참조한다.
- 요구사항(REQ) → 기능(F0~F9) → 태스크 → 코드 변경 → 검증 결과(기능 검수)를 연결한다.
- 회의에서 확정한 내용은 해당 기준 문서에 반영하고, 구현이 필요하면 보드의 작업으로 연결한다.
- 구현되지 않은 합의는 "적용 예정"으로 표시한다.
- 가이드 출처: AI CONNECT 프로젝트 문서 준비 가이드 (PDF). 팀이 함께 볼 공유 위치는 [미정]
