# vision-baseline: 영상 관찰 기준값 정하기 (F10-1)

답변 중 시선·자세를 "정면을 보고 있다 / 벗어났다"로 가를 기준값을 녹화로 정하고, 답변 1건의 `vision` 요약 형식을 정한다. PRD 6번 영상(비전) [제안: 10.28], REQ-15, API.md 3번 `vision` 필드와 연결된다. 서비스 코드가 아니며, F10-2(브라우저 영상 관찰 모듈)가 `features.js`를 가져다 쓴다.

## 1. 목적
- 시선: 정면 응시 비율, 이탈 횟수를 계산할 기준(머리 좌우·상하 각도, 눈동자 점수, 이탈로 셀 최소 지속시간)
- 자세: 어깨 기울기의 기준. 상체 흔들림은 10.29에 뺐다 (6번)
- 위 값을 담는 `vision` 요약 형식(필드 이름)

## 2. 측정값 (프레임마다, `features.js`)
| 값 | 모델 | 계산 |
|---|---|---|
| `yaw`, `pitch`, `roll` | Face Landmarker | 얼굴 변환 행렬에서 뽑은 머리 각도(도). 부호는 카메라 좌표 기준이라 분석은 절댓값만 쓴다 |
| `eye_l/r/u/d` | Face Landmarker | 눈동자 방향 blendshape 점수(0~1), 양쪽 눈 평균. practice-latency-poc와 같은 계산 |
| `tilt` | Pose Landmarker | 양 어깨(11, 12번 점)를 잇는 선의 기울기(도) |

한 프레임은 `|yaw| > yaw`, `|pitch − pitch0| > pitch`, 눈 점수 최댓값 `> eye` 중 하나라도 맞거나 얼굴이 안 보이면 "이탈"이다. `pitch0`은 바른 자세의 pitch(카메라 높이 보정)다.

## 3. 답변 요약 형식 (`summarize()`, vision-v1 초안)
```json
{"gaze": {"front_ratio": 0.82, "away_count": 3},
 "posture": {"shoulder_tilt_deg": 2.1},
 "face_ratio": 0.98, "seconds": 62.3, "module": "vision-v1"}
```
| 필드 | 의미 |
|---|---|
| `gaze.front_ratio` | 답변 중 이탈이 아닌 프레임 비율 |
| `gaze.away_count` | `away_min_ms` 이상 이어진 이탈 구간 수 |
| `posture.shoulder_tilt_deg` | 어깨 기울기 절댓값의 중앙값. 어깨가 안 보이면 `posture`는 null |
| `face_ratio` | 얼굴이 감지된 프레임 비율. 낮으면 다른 값을 믿기 어렵다 |
| `seconds`, `module` | 답변 길이, 계산 방식 버전 |

API.md의 예시에서 `posture.sway`를 빼고 `face_ratio`, `seconds`를 더했다. 녹화 결과를 보고 확정해 API.md에 반영한다.

## 4. 실행
1. 저장소 루트에서 정적 서버를 띄운다: `uv run python -m http.server 8765 --directory model-labs/vision-baseline`
2. 크롬에서 http://localhost:8765/record.html (`localhost`여야 카메라 권한이 뜬다). 모델 로딩에 몇 초 걸린다. 권한을 한 번 거절하면 크롬이 기억해 다시 묻지 않는다. 주소창 왼쪽 사이트 정보 아이콘에서 카메라를 허용으로 바꾸면 페이지가 알아서 다시 켠다 (안 되면 "카메라 다시 시도")
3. 실험 이름(카메라·안경·조명, 예: `laptop-glasses-daylight`)을 적고 "● 녹화 시작". 이름 같은 개인정보는 적지 않는다(결과 파일에 들어간다). 안내 문구대로 7구간(약 2분)을 따라 한다

   | 구간 | 시간 | 동작 | 기대 |
   |---|---|---|---|
   | front_still | 15초 | 바른 자세로 화면 응시 | 정면 |
   | front_talk | 20초 | 답변하듯 말하기(손짓·끄덕임 OK) | 정면 |
   | look_down | 8초 | 책상 메모 보기 | 이탈 (pitch) |
   | look_side | 8초 | 화면 밖 좌우 보기 | 이탈 (yaw) |
   | look_up | 8초 | 위 보며 생각하기 | 이탈 (pitch) |
   | eyes_only | 8초 | 고개는 정면, 눈동자만 옆으로 | 이탈 (눈) |
   | tilt | 8초 | 한쪽 어깨 내려 비스듬히 | 기울기 큼 |

   10.29 이전 녹화에는 `sway`(상체 흔들기 10초) 구간이 더 있다. 분석에서는 쓰지 않는다.
4. 끝나면 구간별 미리보기 표(임시 기준값)가 나온다. "JSON 내려받기" 파일을 `model-labs/vision-baseline/recordings/`에 넣는다
5. 환경(안경, 조명, 카메라 높이)을 바꿔 여러 번 녹화한다
6. 분석: `uv run python -I model-labs/vision-baseline/analyze.py` → 구간별 분포, 제안 기준값, 이탈 최소 지속시간별 이탈 횟수, 녹화별 속도, `results/thresholds.json`

### 화면 구성
[practice-latency-poc](../practice-latency-poc/README.md)와 같은 배치다. 위에서 아래 순서: 상태 줄(진행 상태, 분석 fps, 모델별 추론 시간) → 실험 이름 → 카메라 영상(홍채 점, 어깨선)과 실시간 판정 → 안내 문구와 버튼 → 실시간 측정값 → 구간별 결과 → 속도 표

### 속도 항목
시간은 ms다. 녹화가 끝나면 표가 채워지고 JSON의 `perf`에도 저장된다. analyze.py가 녹화별로 모아 보여 준다.

| 항목 | 의미 |
|---|---|
| WASM 로딩, Face·Pose 모델 로딩 | 라이브러리와 모델 파일을 CDN에서 받아 준비하는 시간. 브라우저 캐시가 있으면 짧다 |
| 카메라 시작 | `getUserMedia` 권한 응답부터 영상 재생까지 |
| 카메라 해상도·fps | 카메라가 실제로 내주는 값 |
| 페이지 열기→측정 준비 | 사용자가 체감하는 첫 대기 시간 (위 항목 합 + 페이지 로딩) |
| Face·Pose 추론 평균 / p95 | 프레임 1장을 각 모델이 분석하는 시간. p95는 느린 5% 경계 |
| 프레임당 합계 평균 / p95 | 두 모델을 합친 시간. 33ms 안이면 30fps를 따라간다. 서비스에서는 녹음·화면 그리기와 같이 돌므로 여유가 필요하다 |
| 분석 fps | 녹화 구간에서 실제로 분석한 프레임 수 / 초 |
| JS 메모리 사용(MB) | 크롬에서만 나온다 |

영상은 저장하지 않는다. `recordings/`의 JSON은 실제 사람의 프레임별 얼굴·자세 숫자라 `.gitignore`로 막고, 구간 단위 집계인 `results/thresholds.json`만 커밋한다.

## 5. 기준값 정하는 방법
- yaw는 정면 구간(front_still, front_talk)과 look_side, pitch는 정면 구간과 look_down·look_up, 눈 점수는 정면 구간과 eyes_only, 어깨 기울기는 front_still과 tilt를 비교한다
- 값마다 "정면 구간은 기준 이하, 대상 구간은 기준 초과"로 가장 잘 나뉘는 값(균형 정확도 최대)을 고른다. 같은 정확도가 여러 값이면 가운데 값을 써서 양쪽 여유를 남긴다
- 이탈 최소 지속시간은 front_talk의 이탈 횟수가 0에 가까우면서 look_* 구간이 1회 이상 잡히는 값을 표에서 고른다

## 6. 결과
기준값은 아직 정하지 않았다. 녹화 수·환경, 제안 기준값, 정확도, 결론은 정한 뒤 여기에 적는다.

### 상체 흔들림 제외 (10.29)
어깨 중점 좌우 위치(어깨너비 단위)의 구간 전체 표준편차로 쟀다. 여러 사람이 녹화한 4개에서 "답변하듯 말하기" 구간(0.040~0.072)과 "상체 흔들기" 구간(0.037~0.090)이 겹쳤고, 1개는 흔들기 구간이 말하기보다 작았다. 말하며 몸을 움직이는 정도가 사람마다 달라 흔들림만 따로 가를 수 없어 관찰 항목에서 뺐다.

## 7. 파일
| 파일 | 역할 |
|---|---|
| `record.html` | 안내형 녹화 페이지. Face·Pose Landmarker(`@mediapipe/tasks-vision` 0.10.14, CDN)를 브라우저에서 돌린다 |
| `features.js` | 프레임 측정값 `features()`, 이탈 판정 `isAway()`, 답변 요약 `summarize()` |
| `analyze.py` | 녹화 JSON을 읽어 기준값을 제안한다 (표준 라이브러리만 사용) |
| `recordings/` | 녹화 JSON (커밋 안 함) |
| `results/thresholds.json` | 집계 결과 (커밋) |
