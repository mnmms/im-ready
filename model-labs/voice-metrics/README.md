# voice-metrics (F3-3)

- 목적: 음성 지표 6종(말 속도, 휴지, 습관어, 음량, 톤, 떨림)의 계산 기준을 정한다
- 입력: 가상 단어 타임스탬프와 합성음, 이소정의 가상 답변 녹음 2건(아이폰, 녹음 파일은 저장소에 두지 않음)
- 방법: [voice_metrics.ipynb](voice_metrics.ipynb)에서 기준값을 바꿔 실행한다. 계산은 모두 `backend/app/metrics.py`를 부른다. 녹음은 `whisper-1`로 전사한 뒤 같은 함수로 계산했다
- 실행: `uv sync --group model-labs` 뒤 노트북 커널을 `.venv`로 고른다

## 결과 (26.10.27, 녹음 2건, 둘 다 일부러 작게 말함)
| | 1번 (습관어 넣음, 13.3초) | 2번 (습관어 없음, 10.3초) |
|---|---|---|
| 습관어: 기본 STT / 습관어 prompt 넣은 STT | 0개 / 3개 (어 1, 음 2) | 0개 / 0개 |
| 음량 평균 (절대, 참고) | 53.4 dB | 50.3 dB |
| 음량 5구간 (답변 중간 대비 dB) | −1.0, −0.2, 0.2, −3.5, −5.2 | 1.7, −2.2, −1.3, −1.6, −1.7 |
| 음량 흐름 (후반 − 전반) | −4.6 dB | −1.2 dB |
| 톤 변동 | 0.83 반음 | 2.74 반음 |
| jitter / shimmer | 1.23 / 7.8 % | 1.99 / 9.08 % |

- 기본 STT는 습관어를 지웠고, 그 시간을 다른 단어에 붙여 단어 시각도 틀어졌다 (1번 "안녕하세요" 7.8초 → prompt 넣으면 1.64초)
- prompt를 넣어도 습관어 없는 녹음에서 습관어를 만들지 않았다
- 두 녹음 모두 작게 말했는데 평균 dB가 50~53으로, 평소 크기 녹음이 없어 비교하지 못했다. 휴대폰 자동 음량 조절이 작은 소리를 키울 수 있어 절대 dB는 판단에 쓰지 않는다
- jitter·shimmer와 톤은 문장 내용·길이에 따라 크게 달라졌다

## 결론 [제안]
- 음량은 답변 시작부터 끝까지를 그 답변의 중간 크기 대비 dB로 본다. 절대 dB는 내지 않는다
- 톤·떨림은 숫자로 보여 주고 아주 클 때만 flag를 붙인다 (톤 6반음, jitter 3%, shimmer 15%, 임시값)
- 음성 지표는 점수가 아니다
- 습관어는 STT에 습관어 예시 prompt를 넣는다 (F2-4에서 박은영과 결정)
- 한계: 녹음 2건, 한 사람·한 기기, 아이폰 카메라 영상(.MOV)의 압축 음성이다. 평소 크기 녹음과 더 긴 답변으로 다시 확인한다

## 녹음 테스트 페이지 (계속 쓰는 도구)
휴대폰으로 가상 답변을 녹음해 올리면 Claude가 전사하고 6개 지표를 계산해 같은 페이지에 결과를 채운다. 모바일에서 노트북 없이 지표를 확인하려고 만들었다.

- 주소: https://claude.ai/artifact/E3Ry4eMCKdji3umW2WMgas (이소정 소유 비공개. 다른 사람은 페이지의 Share 메뉴로 공유받아야 연다)
- 원본: [recording-test/page.html](recording-test/page.html). 고친 뒤 같은 주소로 다시 게시한다 (Artifact 도구에 `url` 지정)
- 분석: [recording-test/analyze.py](recording-test/analyze.py)

**쓰는 순서**
1. 휴대폰에서 페이지를 열고 메모, 휴지 기준, 습관어 목록을 정한다
2. 음성 메모(아이폰)나 녹음 앱(안드로이드)으로 녹음한 파일을 **녹음 파일 올리기**로 올린다. 카메라 영상은 크고 음질이 달라 쓰지 않는다
3. Claude에게 "녹음 올렸어"라고 알린다. 자동 분석은 없다

**Claude가 처리하는 순서**
1. `ArtifactData`로 `recordings` 컬렉션에서 `status == "waiting"` 문서를 읽는다
2. 문서의 `assetId`를 `Artifact` read(`path`)로 내려받는다. `format`이 `wav-base64`면 base64 WAV 텍스트, `raw`면 원본 파일이다
3. 문서를 JSON으로 저장하고 `uv run --with openai python model-labs/voice-metrics/recording-test/analyze.py <내려받은 파일> <문서.json> <결과.json> --filler-prompt`
4. 결과의 `status`, `result`, `transcript`, `metricsVersion`과 `seconds`를 같은 문서에 `update`로 채운다

**주의**
- 녹음은 페이지(claude.ai)에 저장되고 분석 때 OpenAI로 전송된다. 가상 답변만 녹음하고, 다 쓴 녹음은 카드의 **녹음 삭제**로 지운다. 녹음 파일과 내려받은 파일은 저장소에 넣지 않는다
- `ffmpeg`가 PATH에 있어야 `raw` 업로드를 변환한다
