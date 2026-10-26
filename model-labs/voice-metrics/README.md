# voice-metrics (F3-3)

- 목적: 음성 지표 6종(말 속도, 휴지, 습관어, 음량, 톤, 떨림)의 계산 기준을 정한다
- 입력: 가상 단어 타임스탬프와 합성음. 내 녹음은 WAV 경로로 넣고 커밋하지 않는다
- 방법: [voice_metrics.ipynb](voice_metrics.ipynb)에서 기준값을 바꿔 실행한다. 말 속도·휴지·습관어는 `backend/app/metrics.py`를 그대로 부르고, 음량·톤·떨림은 노트북 안의 후보 계산(Praat, `praat-parselmouth`)이다
- 실행: `uv sync --group model-labs` 뒤 노트북 커널을 `.venv`로 고른다
- 결과·결론: 기준이 정해지면 여기에 적고 `backend/app/metrics.py`에 반영한다
