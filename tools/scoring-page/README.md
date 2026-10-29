# 면접관 샘플 답변 채점 페이지

샘플 면접 답변을 BARS 루브릭으로 직접 채점하고, 내 점수를 AI 점수, 의도 점수와 비교하는 claude.ai artifact 페이지다. 각자 자기 claude.ai 계정에 페이지를 올려 개인 연습용으로 쓴다. 점수, 만든 답변, AI 채점 결과는 페이지마다 따로 저장되고 다른 사람의 페이지와 섞이지 않는다.

모든 답변은 가상 데이터다. 실제 이력서나 음성 답변을 넣지 않는다.

## 기능
- **채점:** 답변, 질문, 그 역량의 기준(정의, 행동지표, 반증지표, 1·3·5점 앵커)을 보고 1~5점을 고른다
  - 같은 점수를 한 번 더 누르면 해제된다
  - 메모는 선택이다
  - 키보드: 숫자 1~5, 좌우 화살표로 이동
- **기본 답변 01~30:** F3-2 샘플 답변([answers.json](../../data/samples/score-delivery-samples/answers.json))이다. 의도 점수는 페이지에 넣지 않는다
- **샘플 답변 만들기:** 설정 창에서 개수(3~60), 역량(직무별 "전체" 스위치와 역량별 체크박스), 역량 배분과 점수 배분(같은 비율 / 랜덤)을 고르면 Claude가 가상 답변을 쓴다
  - 만든 답변은 목록 끝(답변 31부터)에 이어 붙는다
  - 한 번도 열지 않은 새 답변은 번호 칸이 점선이다
- **AI 채점:** 답변마다 "이 답변 AI 채점"을 눌러 한다. Claude가 [evaluation.py](../../backend/app/evaluation.py) v1의 읽는 법으로 그 답변 하나를 채점한다. 서비스 평가 모델(gpt-4o-mini)과 다른 모델이다
- **답변별 비교:** 내 점수를 누르면 점수 버튼 아래에 나, AI 채점, 의도 점수 칸이 열린다. AI 근거와 의도 점수의 이유는 "AI 설명"을 펼쳐 본다
- **결과 비교:** 채점한 답변을 모아 나 vs AI, 나 vs 의도 점수, AI vs 의도 점수의 일치 개수, ±1 이내 개수, QWK와 답변별 표를 보여 준다
  - QWK(가중 카파): 1이면 완전 일치, 0이면 우연 수준이다. 점수 차가 클수록 더 깎인다
- **토큰 추정:** 샘플 답변 만들기와 AI 채점에 드는 Claude 토큰을 글자 수로 추정해 보여 준다. Claude 호출이 실제 토큰 수를 알려 주지 않아 추정값이며, 생각 토큰은 빠져 있다

## 내 페이지로 만들기
**준비**
- 이 저장소를 받고 `uv sync`를 마친다
- claude.ai 계정으로 로그인한 Claude Code (Artifact 도구가 있어야 한다)

**에이전트에게 맡길 때** 이렇게 요청한다.
> tools/scoring-page/README.md의 "내 페이지로 만들기"대로 채점 페이지를 내 artifact로 새로 올려줘.

**올리는 순서** (에이전트가 따르는 절차)
1. 페이지를 만든다: `uv run python tools/scoring-page/build_page.py`
2. `tools/scoring-page/page.html`을 Artifact 도구로 **새 artifact**로 올린다. 다른 사람의 artifact 주소를 `url`로 넘기지 않는다
3. 올릴 때 `capabilities`를 아래 값 그대로 넘긴다. 빠지면 점수 저장, 샘플 답변 만들기, AI 채점이 동작하지 않는다
   ```json
   {
     "db": {"rules": [
       {"path": "ratings", "read": "owner", "write": "owner"},
       {"path": "ratings/{self}", "read": "interact", "write": "interact"},
       {"path": "sets", "read": "interact", "write": "interact"},
       {"path": "ai", "read": "interact", "write": "interact"}
     ]},
     "user": {},
     "sample": {}
   }
   ```
4. 받은 주소를 열어 점수 하나를 눌러 본다. 위쪽에 "저장됨"이 뜨면 된다. 처음 "샘플 답변 만들기"나 "이 답변 AI 채점"을 누르면 Claude 사용 허용 창이 뜬다

**새 페이지에 옮겨지지 않는 것**
- 기능은 모두 같다. 페이지 코드가 `page.html` 하나에 다 들어 있기 때문이다
- 데이터는 옮겨지지 않는다. 다른 페이지에서 매긴 점수, 만든 샘플 답변, AI 채점 결과는 새 페이지에 없다. 새 페이지는 기본 답변 30개로 시작한다

**고칠 때**
- `page.template.html`을 고치고 1을 다시 한 뒤, 2에서 자기 페이지 주소를 `url`로 넘겨 같은 주소에 다시 올린다. 이때 `capabilities`는 넘기지 않아도 유지된다
- 기본 답변 순서는 시드(281)로 고정돼 있다. 시드를 바꾸면 이미 저장된 점수의 번호가 어긋난다

## 저장 구조
페이지의 저장소(artifact db)에 이렇게 저장된다.

| 위치 | 내용 | 읽고 쓰는 사람 |
|---|---|---|
| `ratings/<사용자 id>` | `scores`: 기본 답변 점수, `sets.<묶음 id>`: 추가 답변 점수 | 자기 문서만. 페이지 주인은 모두 읽는다 |
| `sets/<묶음 id>` | 한 번 만든 샘플 답변 묶음. 답변, 의도 점수, 그 이유(`intended_why`), 추정 토큰(`usage`) | 페이지를 쓸 수 있는 사람(Contributor 이상) |
| `ai/<묶음 id>`, `ai/base` | 답변별 AI 점수와 근거, 추정 토큰 | 페이지를 쓸 수 있는 사람(Contributor 이상) |

- 새 답변을 열었는지 여부는 저장소가 아니라 브라우저(localStorage)에만 남는다. 다른 기기에서는 다시 점선으로 보인다
- 의도 점수와 AI 점수는 화면에서는 내 점수를 누른 뒤에만 보이지만, 저장소에는 그대로 있다

## 알아 둘 것
- 샘플 답변 만들기와 AI 채점은 누른 사람의 Claude 사용량을 쓴다
- 답변을 쓰는 쪽과 AI 채점하는 쪽이 모두 Claude라서, 나 vs AI 비교는 연습용이다. 사람과 AI의 일치도 검증(REQ-13)에는 쓰지 않는다
- "Claude의 답이 형식에 맞지 않았습니다"가 뜨면 다시 누른다. Claude가 보낸 원래 답은 브라우저 개발자 도구 콘솔에 남는다

## 파일
| 파일 | 내용 |
|---|---|
| [build_page.py](build_page.py) | 기본 답변과 루브릭 TOML로 `page.html`을 만들고, 답변 번호와 원래 ID의 대응표를 [model-labs/rubric/scorer-comparison/key.json](../../model-labs/rubric/scorer-comparison/key.json)에 쓴다 |
| [page.template.html](page.template.html) | 페이지 원본. `__DATA__` 자리에 답변과 기준이 들어간다 |
| [page.html](page.html) | 올리는 파일. `build_page.py`가 만든다 |
