import { useSyncExternalStore } from 'react'
import type { FaceLandmarker, PoseLandmarker } from '@mediapipe/tasks-vision'
import { getCamera, hasVideo } from './camera'
import { baseline, features, summarize, type Baseline, type Frame, type PoseResult, type VisionSummary } from './features'

// Runs MediaPipe Face and Pose Landmarker on the webcam in the browser while an answer is recorded, and turns the
// frames into the `vision` summary for the upload (F10-2). The engine (about 9 MB) is ours; the model files (about
// 9 MB, not in the npm package) come from Google's model storage, same files as the F10-1 recordings. preloadModels()
// starts both on the upload screen, where the flow begins and the page is mostly a form, so the busy
// environment-check screen does not also set them up. Nothing here throws: without a camera or the models an answer
// simply has no vision.

// the WASM engine from the npm package, served by us (vite.config.ts plugin); MediaPipe picks the SIMD build or the
// plain one inside it and fetches only that one
const WASM = `${import.meta.env.BASE_URL}mediapipe-wasm`
const MODELS = 'https://storage.googleapis.com/mediapipe-models'
// F10-1 measured Face + Pose at about 34 ms a frame (just over 30 fps) with nothing else running. Shoulder tilt
// changes slowly, so Pose runs on every 3rd frame and the frames in between keep its last result.
const POSE_EVERY = 3
// The models run on the page's main thread, so analysing every camera frame (30 fps x about 34 ms) leaves no time for
// the screen: the video and the page stutter. Frames are analysed at most every MIN_GAP_MS and the gap grows with the
// measured cost, keeping analysis to about 40% of the time. F10-1 judged as well at 17 fps as at 28.
const MIN_GAP_MS = 50 // with a 30 fps camera this lands at about 15 fps (the next camera frame after the gap)
const BUSY_SHARE = 0.4
const MAX_GAP_MS = 250 // never fewer than 4 analysed frames a second, or a 1.5 s look-away has too few frames
const WARMUP_FRAMES = 3
const BASELINE_MS = 3000
const MIN_FACE_RATIO = 0.6 // a baseline needs the face in most of its frames
const MIN_BASELINE_FRAMES = 12 // 3 s at the 4 fps floor above; fewer (GPU still starting) is too thin to be this person's baseline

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
export const getVision = () => state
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

// A failed load (network down) is forgotten, so the next use tries again
function loadModels(): Promise<Models | null> {
  if (models) return models
  const p = import('@mediapipe/tasks-vision')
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
  models = p
  void p.then((m) => {
    if (!m && models === p) models = null
  })
  return p
}

// Called on the upload screen: loads the models when the browser is idle, without asking for the camera. Browsers
// without idle callbacks (and the test DOM) skip it and load on first use instead.
export function preloadModels() {
  if (!('requestIdleCallback' in window)) return
  window.requestIdleCallback(() => void loadModels(), { timeout: 5000 })
}

// The frame loop: one hidden <video> on the shared camera stream
let video: HTMLVideoElement | null = null
let running = false
let sinks: Frame[][] = [] // frame lists currently being filled (an answer, a baseline capture)

// Callers that arrive while the models load (the face guide, an answer) share one start; starting one loop each ran
// the models several times per frame
let starting: { stream: MediaStream; done: Promise<boolean> } | null = null

function ensureRunning(): Promise<boolean> {
  const stream = getCamera().stream
  if (!hasVideo(stream)) return Promise.resolve(false)
  if (running && video?.srcObject === stream) return Promise.resolve(true)
  if (starting?.stream === stream) return starting.done
  const done = start(stream).finally(() => {
    if (starting?.done === done) starting = null
  })
  starting = { stream, done }
  return done
}

async function start(stream: MediaStream): Promise<boolean> {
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
  await Promise.resolve(video.play()).catch(() => {})
  running = true
  set({ status: 'ready' })
  loop(m, video, stream)
  return true
}

function loop(m: Models, v: HTMLVideoElement, stream: MediaStream) {
  let lastTime = -1
  let n = 0
  let pose: PoseResult | null = null
  let nextAt = 0
  let cost = 0 // smoothed ms per analysed frame
  const tick = () => {
    // the camera closed or changed: stop; the next answer starts a new loop
    if (getCamera().stream !== stream || !hasVideo(stream)) {
      if (video === v) running = false // a newer loop on the new stream keeps running
      return
    }
    const t = performance.now()
    if (t >= nextAt && v.currentTime !== lastTime && sinks.length) {
      lastTime = v.currentTime
      try {
        const face = m.face.detectForVideo(v, t)
        if (n++ % POSE_EVERY === 0) pose = m.pose.detectForVideo(v, t)
        const f = features(face, pose, v.videoWidth, v.videoHeight, t)
        sinks.forEach((s) => s.push(f))
        // the first frames set up the GPU (seconds); an outlier like that would hold the next frame back for long
        const spent = performance.now() - t
        if (n > WARMUP_FRAMES && spent < MAX_GAP_MS) cost = cost ? cost * 0.8 + spent * 0.2 : spent
      } catch {
        // a dropped frame is fine; the summary uses the frames it has
      }
      nextAt = performance.now() + Math.min(MAX_GAP_MS, Math.max(MIN_GAP_MS, cost / BUSY_SHARE))
    }
    requestAnimationFrame(tick)
  }
  requestAnimationFrame(tick)
}

// One answer: start collecting when the recording starts, summarize when it stops
let answerFrames: Frame[] | null = null
let answerStream: MediaStream | null = null
let answerHidden = false // the tab was hidden during the answer

// A hidden tab stops the camera frames being analysed, so the answer would miss looking away in that stretch
document.addEventListener('visibilitychange', () => {
  if (document.hidden && answerFrames) answerHidden = true
})

export function beginAnswer() {
  cancelAnswer()
  const frames: Frame[] = []
  answerFrames = frames
  answerStream = getCamera().stream
  void ensureRunning().then((ok) => {
    if (ok && answerFrames === frames) sinks.push(frames)
  })
}

// [proposed] A camera that went away (or came back) during the answer saw only part of it; that
// answer gets no vision rather than numbers that look whole (PRD 6번)
export function endAnswer(): VisionSummary | null {
  const frames = answerFrames
  const whole = !!answerStream && getCamera().stream === answerStream && hasVideo(answerStream) && !answerHidden
  cancelAnswer()
  return frames && whole ? summarize(frames, state.base) : null
}

export function cancelAnswer() {
  if (answerFrames) sinks = sinks.filter((s) => s !== answerFrames)
  answerFrames = null
  answerStream = null
  answerHidden = false
}

// The face-guide step: about 3 s of looking at the screen becomes this person's baseline
export async function captureBaseline(): Promise<'ok' | 'no-face' | 'unavailable'> {
  if (!(await ensureRunning())) return 'unavailable'
  const frames: Frame[] = []
  sinks.push(frames)
  await new Promise((r) => window.setTimeout(r, BASELINE_MS))
  sinks = sinks.filter((s) => s !== frames)
  const faced = frames.filter((f) => f.face).length
  if (frames.length < MIN_BASELINE_FRAMES || faced / frames.length < MIN_FACE_RATIO) return 'no-face'
  set({ base: baseline(frames) })
  return 'ok'
}

// A new interview starts without the earlier one's baseline
export const clearBaseline = () => set({ base: null })

// Tests start clean
export function resetVision() {
  sinks = []
  starting = null
  answerFrames = null
  answerStream = null
  running = false
  video = null
  models = null
  state = { status: 'idle', base: null }
  listeners.forEach((l) => l())
}
