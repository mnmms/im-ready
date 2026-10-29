import { useSyncExternalStore } from 'react'
import type { FaceLandmarker, PoseLandmarker } from '@mediapipe/tasks-vision'
import { getCamera, hasVideo } from './camera'
import { baseline, features, summarize, type Baseline, type Frame, type PoseResult, type VisionSummary } from './features'

// Runs MediaPipe Face and Pose Landmarker on the webcam in the browser while an answer is recorded, and turns the
// frames into the `vision` summary for the upload (F10-2). The models load on first use from the CDN, same files as
// the F10-1 recordings. Nothing here throws: without a camera or the models an answer simply has no vision.

const VERSION = '0.10.14' // keep with package.json @mediapipe/tasks-vision
const WASM = `https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@${VERSION}/wasm`
const MODELS = 'https://storage.googleapis.com/mediapipe-models'
// F10-1 measured Face + Pose at about 34 ms a frame (just over 30 fps) with nothing else running. Shoulder tilt
// changes slowly, so Pose runs on every 3rd frame and the frames in between keep its last result.
const POSE_EVERY = 3
const BASELINE_MS = 3000
const MIN_FACE_RATIO = 0.6 // a baseline needs the face in most of its frames

export type VisionStatus = 'idle' | 'loading' | 'ready' | 'unavailable'

interface State {
  status: VisionStatus
  base: Baseline | null
}

let state: State = { status: 'idle', base: null }
const listeners = new Set<() => void>()
function set(patch: Partial<State>) {
  state = { ...state, ...patch }
  listeners.forEach((l) => l())
}
export const useVision = () =>
  useSyncExternalStore(
    (l) => {
      listeners.add(l)
      return () => listeners.delete(l)
    },
    () => state,
  )

interface Models {
  face: FaceLandmarker
  pose: PoseLandmarker
}
let models: Promise<Models | null> | null = null

function loadModels(): Promise<Models | null> {
  models ??= import('@mediapipe/tasks-vision')
    .then(async ({ FilesetResolver, FaceLandmarker, PoseLandmarker }) => {
      const files = await FilesetResolver.forVisionTasks(WASM)
      const [face, pose] = await Promise.all([
        FaceLandmarker.createFromOptions(files, {
          baseOptions: { modelAssetPath: `${MODELS}/face_landmarker/face_landmarker/float16/1/face_landmarker.task`, delegate: 'GPU' },
          runningMode: 'VIDEO',
          numFaces: 1,
          outputFaceBlendshapes: true,
          outputFacialTransformationMatrixes: true,
        }),
        PoseLandmarker.createFromOptions(files, {
          baseOptions: { modelAssetPath: `${MODELS}/pose_landmarker/pose_landmarker_lite/float16/1/pose_landmarker_lite.task`, delegate: 'GPU' },
          runningMode: 'VIDEO',
          numPoses: 1,
        }),
      ])
      return { face, pose }
    })
    .catch(() => null)
  return models
}

// The frame loop: one hidden <video> on the shared camera stream
let video: HTMLVideoElement | null = null
let running = false
let sinks: Frame[][] = [] // frame lists currently being filled (an answer, a baseline capture)

async function ensureRunning(): Promise<boolean> {
  const stream = getCamera().stream
  if (!hasVideo(stream)) return false
  if (running && video?.srcObject === stream) return true
  set({ status: 'loading' })
  const m = await loadModels()
  if (!m) {
    set({ status: 'unavailable' })
    return false
  }
  video = document.createElement('video')
  video.muted = true
  video.playsInline = true
  video.srcObject = stream
  await video.play().catch(() => {})
  running = true
  set({ status: 'ready' })
  loop(m, video, stream)
  return true
}

function loop(m: Models, v: HTMLVideoElement, stream: MediaStream) {
  let lastTime = -1
  let n = 0
  let pose: PoseResult | null = null
  const tick = () => {
    // the camera closed or changed: stop; the next answer starts a new loop
    if (getCamera().stream !== stream || !hasVideo(stream)) {
      running = false
      return
    }
    if (v.currentTime !== lastTime && sinks.length) {
      lastTime = v.currentTime
      const t = performance.now()
      try {
        const face = m.face.detectForVideo(v, t)
        if (n++ % POSE_EVERY === 0) pose = m.pose.detectForVideo(v, t)
        const f = features(face, pose, v.videoWidth, v.videoHeight, t)
        sinks.forEach((s) => s.push(f))
      } catch {
        // a dropped frame is fine; the summary uses the frames it has
      }
    }
    requestAnimationFrame(tick)
  }
  requestAnimationFrame(tick)
}

// One answer: start collecting when the recording starts, summarize when it stops
let answerFrames: Frame[] | null = null

export function beginAnswer() {
  cancelAnswer()
  const frames: Frame[] = []
  answerFrames = frames
  void ensureRunning().then((ok) => {
    if (ok && answerFrames === frames) sinks.push(frames)
  })
}

export function endAnswer(): VisionSummary | null {
  const frames = answerFrames
  cancelAnswer()
  return frames ? summarize(frames, state.base) : null
}

export function cancelAnswer() {
  if (answerFrames) sinks = sinks.filter((s) => s !== answerFrames)
  answerFrames = null
}

// The face-guide step: about 3 s of looking at the screen becomes this person's baseline
export async function captureBaseline(): Promise<'ok' | 'no-face' | 'unavailable'> {
  if (!(await ensureRunning())) return 'unavailable'
  const frames: Frame[] = []
  sinks.push(frames)
  await new Promise((r) => window.setTimeout(r, BASELINE_MS))
  sinks = sinks.filter((s) => s !== frames)
  const faced = frames.filter((f) => f.face).length
  if (!frames.length || faced / frames.length < MIN_FACE_RATIO) return 'no-face'
  set({ base: baseline(frames) })
  return 'ok'
}

// Tests start clean
export function resetVision() {
  sinks = []
  answerFrames = null
  running = false
  video = null
  state = { status: 'idle', base: null }
  listeners.forEach((l) => l())
}
