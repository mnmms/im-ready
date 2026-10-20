# CHECKLIST: 문서 준비와 확인 상태

세 단계를 구분한다. **파일 생성**과 **내용 작성**, **팀 확인**은 별개이고, 파일만 만들었다고 나머지를 완료 처리하지 않는다. 변경으로 기존 확인이 유효하지 않게 되면 다시 확인한다.

기준일: 2026-10-20

| 문서 | 파일 생성 | 내용 작성 | 팀 확인 | 미완료·다음에 채울 내용 |
|---|---|---|---|---|
| [AGENTS.md](../AGENTS.md) | [x] | [ ] 초안 | [ ] | 팀 합의로 보완 |
| [CLAUDE.md](../CLAUDE.md) | [x] | [x] 안내만 | [ ] | |
| [README.md](README.md) | [x] | [ ] 초안 | [ ] | |
| [PRD.md](PRD.md) | [x] | [ ] 초안 | [ ] | 질문 수·종료 조건, rubric, 캐릭터 범위, 문제 정의 확인 |
| [ARCHITECTURE.md](ARCHITECTURE.md) | [x] | [ ] 제안 구조 | [ ] | 백엔드 프레임워크 확정, 모델 선택 이유 (D1-3 이후), 배포 범위 |
| [API.md](API.md) | [x] | [ ] 제안 | [ ] | 점수 범위, 오디오 포맷, 리포트 세부 필드 |
| [COLLABORATION.md](COLLABORATION.md) | [x] | [ ] 제안 | [ ] | 담당·검토 영역, 브랜치·커밋 방식 합의 |
| [TEAM_BOARD.md](TEAM_BOARD.md) | [x] | [ ] 담당자·검토자 미정 | [ ] | 팀 구성 후 배정 |
| [PROJECT_REPORT.md](PROJECT_REPORT.md) | [x] | [ ] 기본 틀 | [ ] | 제공된 서식 확인, 팀 정보 |
| [meetings/](meetings/README.md) | [x] 안내 + 회의록 2건 | [ ] 요약 초안 (2026-10-19 두 건) | [ ] | 2026-10-19 회의록 두 건의 팀 확인, 반영 담당 지정 |
| [rubric.md](rubric.md) | [x] 틀만 | [ ] | [ ] | D1-1 |
| [understanding/](understanding/README.md) (선택) | [x] 안내·머리말 양식만 | [ ] 설명 자료 없음 | [ ] | 설명 자료는 필요할 때 추가 |

## 작성 항목별 점검 (내용 작성 단계에서 확인)
- [ ] PRD: 사용자, 문제, 목표, 플로우, 예외 분기, REQ, 범위, 완료 기준, 미정사항
- [ ] ARCHITECTURE: 폴더 구조, 연결 관계, 모델별 역할, 확정/후보 구분
- [ ] API: 기능별 요청·응답 필드, 정상·실패 예시, 연결 기능
- [ ] COLLABORATION: 담당 범위, 코드 기준, 공유·합의 방법, 검토, 브랜치·커밋, 에이전트 활용 기준
- [ ] TEAM_BOARD: 작업 ID, REQ, 담당자, 검토자, 상태, 완료 조건, 선행 작업, 다음 행동
- [ ] PROJECT_REPORT: 기본 정보와 7개 항목

## 프로젝트 이해와 교차 설명 (미실시)
설명 자료 양식과 규칙은 [understanding/README.md](understanding/README.md)를 본다.
- [ ] 팀원 두 사람이 상대 기능을 사용자 입력부터 결과까지 설명
- [ ] 설명 근거 문서·코드와 대조 (코드가 없어 현재는 기획·설계 문서 기준)
- [ ] 막힌 점과 오류를 TEAM_BOARD와 PROJECT_REPORT에 반영

## 적용 제외 항목
- 별도 외부 API 문서: 서비스가 외부 STT·LLM·TTS를 쓰므로 API.md에 우리 서버 API를 기록하고, 외부 서비스 호출 형식은 업체 확정 후 추가한다
- 작업판 외부 도구(artiboard 등): 보류. 현재는 TEAM_BOARD.md 한 곳에서 관리
