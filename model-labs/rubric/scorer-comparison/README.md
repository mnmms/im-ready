# 채점자 비교 (F8-1, REQ-13)

F3-2 샘플 답변 30개를 여러 채점자가 서로 보지 않고 채점해, 의도 점수와 평가 모델(gpt-4o-mini) 점수와 비교한다. 채점자는 Claude 에이전트, 다른 평가 모델, 사람이다. 사람은 [채점 페이지](../../../tools/scoring-page/README.md)로 채점하고, 이 폴더에는 점수를 모아 계산한 기록을 둔다. PRD 8번 "검증 계획" 3단계다.

## 점수 모으기
- 채점자 하나의 점수는 `results/ratings/<이름표>.json` 하나로 둔다. 형식은 `{"scores": {"S01": {"score": 3}}}`이고, 이름표는 agent-claude, human-a, 모델 이름 등으로 짓는다. 계정 id는 저장소에 넣지 않는다
- **에이전트:** 페이지와 같은 자료(답변, 질문, 역량 기준)만 주고 의도 점수와 AI 점수 없이 채점하게 한다
- **평가 모델:** 다른 모델로 바꿔 채점한 결과도 같은 형식으로 넣으면 같은 표로 비교된다. 기준선인 gpt-4o-mini 점수는 [llm-scoring](../llm-scoring/README.md)의 `results/samples30.json`에서 읽는다
- **사람:** [채점 페이지](../../../tools/scoring-page/README.md)에서 기본 답변 01~30을 채점하고, 페이지 저장소의 `ratings/<사용자 id>` 문서 `scores`를 옮겨 온다
- 모은 뒤 `agreement.py`로 계산한다
- 블라인드
  - 답변 ID(`ai-ps-3`)는 끝자리가 의도 점수라 화면에 보이지 않는다. "답변 01~30"으로 순서를 섞어 보여 준다
  - 섞은 순서와 원래 ID의 대응은 [key.json](key.json)에 있다. 채점자는 채점을 마치기 전에 열지 않는다
  - 페이지는 내 점수를 누른 답변의 AI 점수를 바로 보여 준다. 블라인드 채점 결과로 쓸 점수는 AI 점수를 보기 전에 매긴 점수여야 한다

## 파일
| 파일 | 내용 |
|---|---|
| [key.json](key.json) | 답변 번호(S01 …)와 원래 답변 ID의 대응표. [tools/scoring-page/build_page.py](../../../tools/scoring-page/build_page.py)가 만든다 |
| [agreement.py](agreement.py) | `results/ratings/*.json`을 읽어 일치도를 계산하고 `results/agreement.json`을 쓴다 |
| `results/ratings/<채점자>.json` | 채점자별 점수 |
| [results/agreement.json](results/agreement.json) | 일치도 계산 결과 |

```
uv run python model-labs/rubric/scorer-comparison/agreement.py
```

**일치도 지표**
- 일치: 같은 점수의 개수
- ±1: 1점 이내로 다른 개수
- QWK (가중 카파): 1이면 완전 일치, 0이면 우연 수준이다. 크게 어긋날수록 더 깎인다
- 의도 점수별 분포
- AI와 2점 이상 차이 난 답변 목록

## 결과
### 26.10.28 에이전트 채점 1벌 (사람 채점 아님)
- **채점한 쪽:** Claude 하위 에이전트다. 페이지와 같은 자료(답변, 질문, 역량 기준)만 받았고, 의도 점수와 AI 점수는 보지 않았다.
- **결과:** 의도 점수와 30/30 일치했다.

| 비교 | 일치 | ±1 이내 | QWK |
|---|---|---|---|
| 에이전트 vs 의도 점수 | 30/30 | 30/30 | 1.0 |
| 에이전트 vs AI(gpt-4o-mini 최빈) | 17/30 | 30/30 | 0.902 |
| AI vs 의도 점수 (참고) | 17/30 | 30/30 | 0.902 |

**해석과 한계**
- **독립 채점자가 아니다.** 답변을 쓴 것도 Claude이고, 같은 앵커 문장을 보고 썼다. 그래서 "답변이 앵커대로 쓰였다"는 확인일 뿐, 사람과 AI의 일치도(REQ-13)는 아니다.
- **AI와의 차이는 gpt-4o-mini 쪽 문제로 보인다.** 에이전트는 의도대로 줬고, 차이 13개는 gpt-4o-mini가 5점 답변 7개에 4점, 1점 답변 3개에 2점, 3점 답변 3개에 2·4점을 준 것이다(`model-labs/rubric/llm-scoring`). 평가 모델의 양 끝 몰림 경향과 같다.
- **사람 채점은 아직이다.** F8-1 완료 조건(사람 2~3명)은 채점자가 각자 채점 페이지를 만들어 진행한다.
