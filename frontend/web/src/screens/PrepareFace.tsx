import { useEffect, useRef, useState } from 'react'
import { CameraView } from '../components/Camera'
import FaceOverlay, { type FaceState } from '../components/FaceOverlay'
import { useSecretTaps } from '../vision/secretTaps'
import { PageTitle } from '../components/Layout'
import { PrepHeader } from '../components/Prep'
import { to } from '../router'
import { CAMERA_DENIED_GUIDE, CAMERA_LOST_GUIDE, useCamera } from '../vision/camera'
import { captureBaseline, useVision } from '../vision/observer'

type Step = 'wait' | 'capturing' | 'ok' | 'no-face' | 'tilted' | 'unavailable'

const MESSAGES: Record<Step, string> = {
  wait: '카메라를 켜는 중이에요.',
  capturing: '화면을 바라봐 주세요. 3초 동안 정면 기준을 잡아요.',
  ok: '정면 기준을 잡았어요. 고개를 돌리거나 눈을 옆으로 돌려 보면 얼굴 외곽선이 주황색으로 바뀌어요.',
  'no-face': '얼굴이 잘 보이지 않아요. 얼굴을 화면 가운데에 맞추고 다시 맞춰 주세요.',
  tilted: '자세가 기울어 있어 정면 기준으로 잡지 않았어요. 어깨와 머리를 바로 하고 다시 맞춰 주세요.',
  unavailable: '지금은 시선·자세를 볼 수 없어요. 면접은 그대로 진행돼요. 인터넷 연결을 확인하고 다시 맞춰 볼 수 있어요.',
}

// The face guide also takes this person's facing baseline for the gaze summary (F10-2): cameras sit at different
// heights and eye scores lean differently per person (F10-1)
export default function PrepareFace() {
  const camera = useCamera()
  const vision = useVision()
  const [step, setStep] = useState<Step>(vision.base ? 'ok' : 'wait')
  const [tries, setTries] = useState(0)
  // an earlier baseline (coming back to this step) is kept unless the user asks to take it again
  const hadBase = useRef(!!vision.base)
  const secretTap = useSecretTaps()
  const [face, setFace] = useState<FaceState>('none')

  useEffect(() => {
    if (camera.status !== 'on' || (hadBase.current && tries === 0)) return
    let live = true
    setStep('capturing')
    void captureBaseline().then((r) => live && setStep(r))
    return () => {
      live = false
    }
  }, [camera.status, tries])

  const message =
    camera.status === 'denied'
      ? CAMERA_DENIED_GUIDE
      : camera.status === 'lost'
        ? CAMERA_LOST_GUIDE
        : vision.status === 'loading' && step === 'capturing'
          ? '얼굴 인식을 준비하고 있어요. 잠시만 기다려 주세요.'
          : MESSAGES[step]
  // "다시 맞추기" takes the baseline again (after moving the seat or the camera, or when the face was not seen)
  const refit = camera.status === 'on' && (step === 'ok' || step === 'no-face' || step === 'tilted' || step === 'unavailable')
  // shown over the video: the baseline being taken, then whether the person is facing the screen right now
  const cap = vision.capture
  const badge = camera.status !== 'on'
    ? null
    : cap
      ? {
          kind: 'capture',
          text: `정면 기준 재는 중 · ${(cap.progress * 3).toFixed(1)} / 3초 · 얼굴 인식 ${Math.round(cap.faceRatio * 100)}%` +
            (cap.tilted ? ' · 자세를 바로 해 주세요' : ''),
        }
      : vision.base
        ? face === 'none'
          ? { kind: 'none', text: '얼굴을 찾고 있어요' }
          : face === 'front'
            ? { kind: 'front', text: '지금 정면을 보고 있어요' }
            : face === 'tilted'
              ? { kind: 'away', text: '자세가 기울었어요 · 어깨와 머리를 바로 해 주세요' }
              : face === 'both'
                ? { kind: 'away', text: '시선과 자세를 맞춰 주세요' }
                : { kind: 'away', text: '시선이 벗어났어요' }
        : null
  return (
    <div className="screen">
      <PrepHeader />
      <main className="container face">
        <PageTitle title="정면을 바라보고 얼굴을 화면에 맞춰주세요" lead="더 정확한 분석을 위해 얼굴이 화면 중앙에 오도록 해주세요." />
        <section className="card" aria-label="정면 맞추기">
          {/* 5 taps on the live camera image open the hidden gaze/posture check panel (components/VisionDebug). Only
              the video counts: taps on "카메라 다시 켜기" or the dark slot must never open it */}
          <div className="frame" onClick={(e) => camera.status === 'on' && (e.target as HTMLElement).tagName === 'VIDEO' && secretTap()}>
            <CameraView label="정면 안내 카메라 미리보기" className="video" />
            {camera.status === 'on' && <FaceOverlay onState={setFace} />}
            {/* the live facing/away line changes many times a second, so it is not announced; the status line below is */}
            {badge && (
              <span className={`face-badge ${badge.kind}`} aria-hidden="true">
                {badge.text}
              </span>
            )}
            {cap && <progress className="face-progress" max={1} value={cap.progress} aria-label="정면 기준 재는 중" />}
            <b className="tl" aria-hidden="true" />
            <b className="tr" aria-hidden="true" />
            <b className="bl" aria-hidden="true" />
            <b className="br" aria-hidden="true" />
          </div>
          <p role="status" className="sub">
            {message}
          </p>
          {refit && (
            <p id="refit-help" className="sub">
              자리나 카메라 위치를 바꿨다면 <strong>다시 맞추기</strong>를 눌러 주세요. 3초 동안 화면을 보는 모습을 다시 재서, 답변 중 시선을 판단하는 정면 기준을 새로 잡아요.
            </p>
          )}
          <div className="row-between actions">
            <a className="btn" href={to('prepare/speak')}>
              이전
            </a>
            <span className="row">
              {refit && (
                <button type="button" className="btn" aria-describedby="refit-help" onClick={() => setTries(tries + 1)}>
                  다시 맞추기
                </button>
              )}
              <a className="btn-primary" href={to('prepare/routine')}>
                다음
              </a>
            </span>
          </div>
        </section>
      </main>
    </div>
  )
}
