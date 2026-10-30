import { useEffect } from 'react'
import { useCamera } from '../vision/camera'
import { THRESHOLDS, type Frame, type Baseline } from '../vision/features'
import { keepObserving, toggleVisionDebug, useVision, useVisionDebug } from '../vision/observer'

// Hidden check panel for trying the gaze/posture numbers with a real face (F10-3). Opened by 5 taps within 3 s on the
// face-guide camera (vision/secretTaps.ts); it stays over the following screens until closed. Shows only numbers
// computed in this browser; nothing extra is sent anywhere.

const n = (v: number | undefined, digits = 1) => (v === undefined ? '-' : v.toFixed(digits))

function deviations(f: Frame, b: Baseline) {
  const eyes = (['eyeL', 'eyeR', 'eyeU', 'eyeD'] as const).map((k) => (f[k] ?? 0) - b[k])
  return { yaw: Math.abs((f.yaw ?? 0) - b.yaw), pitch: Math.abs((f.pitch ?? 0) - b.pitch), eye: Math.max(...eyes) }
}

export default function VisionDebug() {
  const d = useVisionDebug()
  const vision = useVision()
  const camera = useCamera()
  useEffect(() => {
    if (d.on && camera.status === 'on') keepObserving()
  }, [d.on, camera.status, camera.stream])
  if (!d.on) return null
  const f = d.frame
  const dev = f?.face && vision.base ? deviations(f, vision.base) : null
  return (
    <aside className="vision-debug" aria-label="영상 관찰 확인 패널">
      <div className="row-between">
        <strong>영상 관찰 확인</strong>
        <button type="button" className="btn" onClick={toggleVisionDebug}>
          닫기
        </button>
      </div>
      <dl>
        <dt>상태</dt>
        <dd>
          카메라 {camera.status} · 모델 {vision.status} · {d.fps} fps
        </dd>
        <dt>정면 기준</dt>
        <dd>{vision.base ? `잡음 (yaw ${n(vision.base.yaw)}°, pitch ${n(vision.base.pitch)}°)` : '없음 (정면 맞추기 전)'}</dd>
        <dt>지금</dt>
        <dd className={d.away ? 'away' : ''}>
          {!f ? '-' : !f.face ? '얼굴 없음 → 이탈' : d.away === null ? '판정은 기준을 잡은 뒤' : d.away ? '이탈' : '정면'}
        </dd>
        <dt>고개 좌우</dt>
        <dd>{dev ? `${n(dev.yaw)}° (기준 ${THRESHOLDS.yaw}°)` : `${n(f?.yaw)}°`}</dd>
        <dt>고개 위아래</dt>
        <dd>{dev ? `${n(dev.pitch)}° (기준 ${THRESHOLDS.pitch}°)` : `${n(f?.pitch)}°`}</dd>
        <dt>눈 점수 상승</dt>
        <dd>{dev ? `+${n(dev.eye, 2)} (기준 +${THRESHOLDS.eye})` : '-'}</dd>
        <dt>깜빡임</dt>
        <dd>
          {n(f?.blink, 2)} (넘으면 눈 판정 제외 {THRESHOLDS.blink})
        </dd>
        <dt>어깨 기울기</dt>
        <dd>{f?.pose ? `${n(f.tilt === undefined ? undefined : Math.abs(f.tilt))}° (안내 3°)` : '어깨 안 보임'}</dd>
        <dt>답변 중 프레임</dt>
        <dd>{d.answerFrames}</dd>
      </dl>
      <strong>마지막 답변 요약 (업로드한 값)</strong>
      <pre>{d.lastAt === null ? '아직 없음' : d.last ? JSON.stringify(d.last, null, 1) : '보내지 않음 (카메라 없음 또는 도중에 끊김)'}</pre>
    </aside>
  )
}
