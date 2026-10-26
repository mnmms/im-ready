# model-labs

모델 성능 테스트와 개선 기록과 코드. LLM·음성AI 태그의 주 업무 중 하나다. [제안]

- **대상**: [rubric](rubric/README.md) 원본과 보정, 모델 후보 비교 실험(LLM, STT, TTS), 질문 생성·평가·페르소나 프롬프트의 개선 기록, 평가셋 구성, 개선 전후 비교
- **범위**: 평가 검증(사람 채점과 AI 채점 일치도)은 MVP에 포함한다 ([PRD.md](../docs/PRD.md) REQ-13, 8번 검증 계획). MVP는 모델을 1개씩 골라 개발하고(F0-5), 후보 비교 실험은 개발 이후 한다(F8-3) [확정: 10.22]. 로컬 모델 비교와 파인튜닝은 확장 단계다
- **실험용 원본 파일**: 개발용 실험 이력서·음성 파일은 저장해 성능 비교에 쓴다 [확정: 10.22]. 저장 위치는 [미정]이며 저장소에는 커밋하지 않는다
- **구성**: 테스트 하나는 폴더 하나(`model-labs/<주제>/`)로 두고, 그 안의 README에 목적, 입력, 방법, 결과, 결론을 적는다. 평가셋은 가상 데이터로 이 폴더 안에 둔다
- **입력**: [data/samples/](../data/samples/README.md)의 가상 데이터만 쓴다. 팀원의 실제 음성이나 답변은 git 밖에서 보고, 개인정보 없는 요약만 커밋한다
- **반영**: 좋은 결과가 나오면 `backend/`의 프롬프트를 갱신하고 커밋 메시지에 근거 폴더를 적는다. rubric은 [rubric/](rubric/README.md)가 원본이다. 판단과 선택 이유는 [ARCHITECTURE.md](../docs/ARCHITECTURE.md) 4번에 적는다
- **주의**: [rubric/](rubric/README.md)는 `backend/`가 실행 중에 읽는 파일이다. 이동·삭제·형식 변경 전에 backend를 확인한다. 배포를 하게 되면 `backend/`만 배포할 때 이 파일을 읽을 수 있는지 다시 정한다
- **의존성**: 루트 `pyproject.toml`의 그룹으로 관리한다. `uv add --group model-labs <package>`
- 데이터 분석 기록은 [data-analysis/](../data-analysis/README.md)에 둔다
