# model-test

모델 성능 테스트와 개선 기록과 코드. AI 태그의 주 업무 중 하나다. [제안]

- **대상**: STT 후보 비교, 질문 생성·평가·페르소나 프롬프트와 rubric 개선, 평가셋 구성, 개선 전후 비교
- **범위**: 정량 검증 실험은 범위 제외 [확정]이므로 간이 비교와 육안 확인 수준으로 한다 ([PRD.md](../docs/PRD.md) 5번)
- **구성**: 테스트 하나는 폴더 하나(`model-test/<주제>/`)로 두고, 그 안의 README에 목적, 입력, 방법, 결과, 결론을 적는다. 평가셋은 가상 데이터로 이 폴더 안에 둔다
- **입력**: [data/samples/](../data/samples/README.md)의 가상 데이터만 쓴다. 팀원의 실제 음성이나 답변은 git 밖에서 보고, 개인정보 없는 요약만 커밋한다
- **반영**: 좋은 결과가 나오면 `backend/`의 프롬프트와 rubric을 갱신하고 커밋 메시지에 근거 폴더를 적는다. 판단과 선택 이유는 [ARCHITECTURE.md](../docs/ARCHITECTURE.md) 4번에 적는다
- **의존성**: 루트 `pyproject.toml`의 그룹으로 관리한다. `uv add --group model-test <package>`
- 데이터 분석 기록은 [data-analysis/](../data-analysis/README.md)에 둔다
