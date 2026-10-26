# data-analysis

데이터 분석 기록과 코드. LLM·음성AI 태그의 주 업무 중 하나다. [제안]

- **대상**: 서비스 입력 데이터(이력서 텍스트, 음성 답변)와 분석 결과(음성 지표, rubric 평가 결과)의 분포와 오류 확인
- **구성**: 분석 하나는 폴더 하나(`data-analysis/<주제>/`)로 두고, 그 안의 README에 목적, 입력, 방법, 결과, 결론을 적는다
- **입력**: [data/samples/](../data/samples/README.md)의 가상 데이터만 쓴다. 팀원의 실제 음성이나 답변은 git 밖에서 보고, 개인정보 없는 요약만 커밋한다
- **결론**: 서비스에 영향이 있으면 [ARCHITECTURE.md](../docs/ARCHITECTURE.md)나 [PRD.md](../docs/PRD.md)에 링크로 반영한다
- **의존성**: 루트 `pyproject.toml`의 그룹으로 관리한다. `uv add --group data-analysis <package>`
- **노트북**: 쓰는 경우 출력(음성 내용, 결과)을 지운 뒤 커밋한다
- 모델 성능 테스트와 개선 기록은 [model-labs/](../model-labs/README.md)에 둔다
