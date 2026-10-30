import { useSyncExternalStore } from 'react'
import type { FaceLandmarker, PoseLandmarker } from '@mediapipe/tasks-vision'
import { getCamera, hasVideo } from './camera'
import { baseline, features, isAway, summarize, type Baseline, type Frame, type PoseResult, type VisionSummary } from './features'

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
  const tick = () => {
    // the camera closed or changed: stop; the next answer starts a new loop
    if (getCamera().stream !== stream || !hasVideo(stream)) {
      running = false
      return
    }
    if (v.currentTime !== lastTime && (sinks.length || debug.on)) {
      lastTime = v.currentTime
      const t = performance.now()
      try {
        const face = m.face.detectForVideo(v, t)
        if (n++ % POSE_EVERY === 0) pose = m.pose.detectForVideo(v, t)
        const f = features(face, pose, v.videoWidth, v.videoHeight, t)
        sinks.forEach((s) => s.push(f))
        if (debug.on) showDebugFrame(f, t)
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
let answerStream: MediaStream | null = null

export function beginAnswer() {
  cancelAnswer()
  const frames: Frame[] = []
  answerFrames = frames
  answerStream = getCamera().stream
  void ensureRunning().then((ok) => {
    if (ok && answerFrames === frames) sinks.push(frames)
  })
}

// [proposed] A camera that went away (or came back) during the answer saw only part of it; that answer gets no vision
// rather than numbers that look whole (PRD 6번)
export function endAnswer(): VisionSummary | null {
  const frames = answerFrames
  const whole = !!answerStream && getCamera().stream === answerStream && hasVideo(answerStream)
  cancelAnswer()
  const summary = frames && whole ? summarize(frames, state.base) : null
  setDebug({ last: summary, lastAt: Date.now() })
  return summary
}

export function cancelAnswer() {
  if (answerFrames) sinks = sinks.filter((s) => s !== answerFrames)
  answerFrames = null
  answerStream = null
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

// Hidden check view for trying the numbers with a real face (5 taps on the face-guide camera, components/VisionDebug).
// While it is on the loop analyses every frame, not only during answers; the view updates 5 times a second.
export interface VisionDebug {
  on: boolean
  fps: number
  frame: Frame | null // the latest frame
  away: boolean | null // its judgement; null before the face guide sets a baseline
  answerFrames: number // frames gathered for the answer being recorded
  last: VisionSummary | null // what the last answer uploaded (null: none, e.g. no camera or it went away)
  lastAt: number | null
}

const DEBUG_OFF: VisionDebug = { on: false, fps: 0, frame: null, away: null, answerFrames: 0, last: null, lastAt: null }
let debug = DEBUG_OFF
const debugListeners = new Set<() => void>()
function setDebug(patch: Partial<VisionDebug>) {
  debug = { ...debug, ...patch }
  debugListeners.forEach((l) => l())
}
export const useVisionDebug = () =>
  useSyncExternalStore(
    (l) => {
      debugListeners.add(l)
      return () => debugListeners.delete(l)
    },
    () => debug,
  )

let fpsFrames = 0
let fpsFrom = 0
let shownAt = 0
function showDebugFrame(f: Frame, t: number) {
  fpsFrames++
  if (t - fpsFrom >= 1000) {
    setDebug({ fps: Math.round((fpsFrames * 1000) / (t - fpsFrom)) })
    fpsFrames = 0
    fpsFrom = t
  }
  if (t - shownAt < 200) return
  shownAt = t
  setDebug({ frame: f, away: state.base ? isAway(f, state.base) : null, answerFrames: answerFrames?.length ?? 0 })
}

export function toggleVisionDebug() {
  setDebug({ on: !debug.on })
  if (debug.on) void ensureRunning()
}

// The panel calls this when the camera comes back, so the live numbers resume without an answer
export function keepObserving() {
  if (debug.on) void ensureRunning()
}

// Tests start clean
export function resetVision() {
  debug = DEBUG_OFF
  sinks = []
  answerFrames = null
  answerStream = null
  running = false
  video = null
  models = null
  state = { status: 'idle', base: null }
  listeners.forEach((l) => l())
}
