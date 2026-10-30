import { useEffect, useRef, useState } from 'react'
import { useCamera, type CameraStatus } from '../vision/camera'
import { POSTURE, THRESHOLDS, VISION_MODULE } from '../vision/features'
import { keepObserving, resetAwayCount, toggleVisionDebug, useVision, useVisionDebug, type VisionStatus } from '../vision/observer'

// Hidden check panel for trying the gaze/posture numbers with a real face (F10-3). Opened by 5 taps within 3 s on the
// face-guide camera (vision/secretTaps.ts); it stays over the following screens until closed. It shows how a frame
// is judged (each gaze and posture check against its threshold), how many look-aways have counted (the 1.5 s rule),
// and how the answer's summary builds up. Only numbers computed in this browser; nothing extra is sent anywhere.

const CAMERA_LABEL: Record<CameraStatus, string> = { off: '꺼짐', asking: '허용 묻는 중', on: '켜짐', denied: '거부됨', lost: '끊김' }
const MODEL_LABEL: Record<VisionStatus, string> = { idle: '아직 안 씀', loading: '불러오는 중', ready: '준비 완료', unavailable: '못 불러옴' }

const n = (v: number | undefined | null, digits = 1) => (v === undefined || v === null ? '-' : v.toFixed(digits))

// One check: the bar fills to the value, the line marks the threshold; past it the bar turns orange
function Check({ name, value, limit, unit, note }: { name: string; value: number | null; limit: number; unit: string; note?: string }) {
  const over = value !== null && value > limit
  const max = limit * 2
  return (
    <div className={`vd-check${over ? ' over' : ''}`}>
      <span>{name}</span>
      <span className="vd-bar" aria-hidden="true">
        <i style={{ width: `${Math.min(100, ((value ?? 0) / max) * 100)}%` }} />
        <b style={{ left: '50%' }} />
      </span>
      <span>
        {value === null ? note ?? '-' : `${n(value, unit === '' ? 2 : 1)}${unit}`} / {limit}
        {unit}
      </span>
    </div>
  )
}

export default function VisionDebug() {
  const d = useVisionDebug()
  const vision = useVision()
  const camera = useCamera()
  useEffect(() => {
    if (d.on && camera.status === 'on') keepObserving()
  }, [d.on, camera.status, camera.stream])
  // dragged by its title bar, so it can sit beside the face while looking at the screen. The drag moves the box
  // directly (no re-render per mouse move); the place is kept in state when the drag ends.
  const [pos, setPos] = useState<{ x: number; y: number } | null>(null)
  const drag = useRef<{ dx: number; dy: number; x: number; y: number } | null>(null)
  if (!d.on) return null

  const onDown = (e: React.PointerEvent<HTMLDivElement>) => {
    if ((e.target as HTMLElement).closest('button')) return
    const box = (e.currentTarget.parentElement as HTMLElement).getBoundingClientRect()
    drag.current = { dx: e.clientX - box.left, dy: e.clientY - box.top, x: box.left, y: box.top }
    e.currentTarget.setPointerCapture(e.pointerId)
  }
  const onMove = (e: React.PointerEvent<HTMLDivElement>) => {
    if (!drag.current) return
    const panel = e.currentTarget.parentElement as HTMLElement
    const x = Math.min(Math.max(0, e.clientX - drag.current.dx), window.innerWidth - panel.offsetWidth)
    const y = Math.min(Math.max(0, e.clientY - drag.current.dy), window.innerHeight - 40)
    Object.assign(drag.current, { x, y })
    Object.assign(panel.style, { left: `${x}px`, top: `${y}px`, bottom: 'auto' })
  }
  const onUp = () => {
    if (drag.current) setPos({ x: drag.current.x, y: drag.current.y })
    drag.current = null
  }
  const f = d.frame
  const dev = d.dev
  const verdict = !f ? '-' : !f.face ? '이탈 (얼굴 없음)' : d.away === null ? '기준을 잡은 뒤 판정' : d.away ? '이탈' : '정면'
  const minS = THRESHOLDS.awayMinMs / 1000
  return (
    <aside
      className="vision-debug"
      aria-label="영상 관찰 확인 패널"
      style={pos ? { left: pos.x, top: pos.y, bottom: 'auto', maxHeight: `calc(100vh - ${pos.y + 12}px)` } : undefined}
    >
      <div className="row-between vd-head" title="끌어서 옮기기" onPointerDown={onDown} onPointerMove={onMove} onPointerUp={onUp} onPointerCancel={onUp}>
        <strong>영상 관찰 확인</strong>
        <button type="button" className="btn" onClick={toggleVisionDebug}>
          닫기
        </button>
      </div>
      <div className="vd-sub">
        카메라 {CAMERA_LABEL[camera.status]} · 분석 모델 {MODEL_LABEL[vision.status]} · 분석 {d.fps} fps · 프레임당 {d.ms}ms · 계산 방식{' '}
        {VISION_MODULE}
      </div>

      <section>
        <h4>1. 정면 기준 (정면 맞추기에서 잰 내 평소 값)</h4>
        {vision.base ? (
          <div className="vd-sub">
            프레임 {vision.baseFrames}개의 중앙값 · 고개 좌우 {n(vision.base.yaw)}° · 위아래 {n(vision.base.pitch)}° · 두부 측방 경사{' '}
            {n(vision.base.roll)}° · 눈 L{n(vision.base.eyeL, 2)} R{n(vision.base.eyeR, 2)} U{n(vision.base.eyeU, 2)} D{n(vision.base.eyeD, 2)}
          </div>
        ) : (
          <div className="vd-sub">아직 없음. 기준 없이 답하면 그 답변 자체를 기준으로 삼아요</div>
        )}
      </section>

      <section>
        <h4>2. 시선: 지금 프레임, 셋 중 하나라도 넘으면 이탈</h4>
        <div className={`vd-verdict ${d.away || (f && !f.face) ? 'away' : ''}`}>{verdict}</div>
        <Check name="고개 좌우" value={dev ? dev.yaw : null} limit={THRESHOLDS.yaw} unit="°" />
        <Check name="고개 위아래" value={dev ? dev.pitch : null} limit={THRESHOLDS.pitch} unit="°" />
        <Check name="눈 점수 상승" value={dev ? dev.eye : null} limit={THRESHOLDS.eye} unit="" note={dev ? '깜빡임 → 제외' : '-'} />
        <div className="vd-sub">깜빡임 {n(f?.blink, 2)} (0.5 넘으면 눈 판정 제외)</div>
      </section>

      <section>
        <h4>3. 시선 이탈 횟수</h4>
        <div className="row-between">
          <span className="vd-count">{d.awayCount}회</span>
          <button type="button" className="btn" onClick={resetAwayCount}>
            다시 세기
          </button>
        </div>
        <div className="vd-sub">
          패널을 연(다시 센) 뒤 셈. 벗어난 상태가 {minS}초 넘게 이어질 때마다 1회이고, 길게 벗어나 있어도 정면으로 돌아오기 전까지는 1회예요
        </div>
        <div className="vd-strip" aria-label="최근 10초 프레임별 시선 판정">
          {d.history.map((h, i) => (
            <i key={i} className={h.mark} />
          ))}
        </div>
        <div className="vd-sub">프레임별 판정 기록 (왼쪽 10초 전 → 오른쪽 지금) · 초록 정면 · 주황 이탈 · 회색 얼굴 없음</div>
      </section>

      <section>
        <h4>4. 자세: 지금 프레임, 둘 중 하나라도 넘으면 기울어짐</h4>
        <div className={`vd-verdict ${d.tilted ? 'away' : ''}`}>{!d.posture ? '어깨가 안 보임' : d.tilted ? '기울어짐' : '바른 자세'}</div>
        <Check name="어깨 수평" value={d.posture ? d.posture.shoulder : null} limit={POSTURE.shoulder} unit="°" />
        <Check name="두부 측방 경사" value={d.posture ? d.posture.head : null} limit={POSTURE.headFrame} unit="°" note={d.posture ? '기준 없음' : '-'} />
        <div className="vd-sub">어깨 수평은 양 어깨 관절을 잇는 선의 기울기, 두부 측방 경사는 머리가 한쪽 어깨 쪽으로 기운 각도(정면 기준 대비)예요</div>
      </section>

      <section>
        <h4>5. 답변 중 누적 (녹음하는 동안)</h4>
        {d.tally ? (
          <div className="vd-sub">
            프레임 {d.answerFrames} · 얼굴 {Math.round(d.tally.face_ratio * 100)}% · 정면 {Math.round(d.tally.gaze.front_ratio * 100)}% · 이탈{' '}
            {d.tally.gaze.away_count}회 · {d.tally.seconds}초
            <br />
            {d.tally.posture
              ? `어깨 수평 ${d.tally.posture.shoulder_tilt_deg}° · 두부 측방 경사 ${d.tally.posture.head_tilt_deg ?? '-'}° · 기운 시간 ${Math.round(d.tally.posture.tilted_ratio * 100)}%`
              : '어깨가 안 보여 자세 없음'}
          </div>
        ) : (
          <div className="vd-sub">녹음 중이 아님</div>
        )}
      </section>

      <section>
        <h4>6. 마지막 답변 요약 (업로드한 값)</h4>
        <pre>{d.lastAt === null ? '아직 없음' : d.last ? JSON.stringify(d.last, null, 1) : '보내지 않음 (카메라 없음 또는 도중에 끊김)'}</pre>
      </section>
    </aside>
  )
}
