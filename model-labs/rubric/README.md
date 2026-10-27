# Rubric 검증 실험 (F8, REQ-13)

평가 기준이 사람 판단과 맞는지 확인하고 보정하는 **실험** 폴더다. 평가 기준 자체의 원본은 [backend/app/rubric/](../../backend/app/rubric/README.md)(TOML)이고, 역량을 고른 근거는 [docs/research/competency-basis.md](../../docs/research/competency-basis.md)에 있다. 이렇게 나눈 이유는 [backend/app/rubric/README.md](../../backend/app/rubric/README.md)의 "왜 여기에 두나" [제안: 10.27]에 적었다.

## 할 일
- 사람 채점과 AI 채점의 일치도를 비교하고, 불일치가 큰 앵커를 고친 뒤 다시 채점한다 (REQ-13, F8-1, F8-2)
- 같은 답변을 10회 이상 반복 채점해 점수 편차를 본다 (10.23 회의록 부록 논의안)
- 실험 하나는 이 폴더 아래 하위 폴더 하나로 두고, README에 목적, 입력, 방법, 결과, 결론을 적는다 ([model-labs/README.md](../README.md))
- 실험 결과로 앵커를 고치면 `backend/app/rubric/`의 TOML을 고치고 `version`을 올리며, 그 README의 개정 이력에 이 폴더의 근거 실험을 링크한다

점수 분포 분석은 [data-analysis/](../../data-analysis/README.md)에 기록한다.
