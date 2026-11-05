import { useSyncExternalStore } from 'react'
import type { FaceLandmarker, PoseLandmarker } from '@mediapipe/tasks-vision'
import { getCamera, hasVideo } from './camera'
import { baseline, baselineTilted, deviations, features, guideTilted, isAway, isTilted, postureOf, summarize, THRESHOLDS, type Baseline, type Frame, type PoseResult, type VisionSummary } from './features'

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
// the screen: the video, the outline and dragging stutter. Frames are analysed at most every MIN_GAP_MS and the gap
// grows with the measured cost, keeping analysis to about 40% of the time. F10-1 judged as well at 17 fps as at 28.
const MIN_GAP_MS = 50 // with a 30 fps camera this lands at about 15 fps (the next camera frame after the gap)
const BUSY_SHARE = 0.4
const MAX_GAP_MS = 250 // never fewer than 4 analysed frames a second, or a 1.5 s look-away has too few frames
const WARMUP_FRAMES = 3
const BASELINE_MS = 3000
const MIN_FACE_RATIO = 0.6 // a baseline needs the face in most of its frames
// Face Landmarker points around the face, in order (MediaPipe's FACE_OVAL connections), for the outline on screen
const FACE_OVAL = [10, 338, 297, 332, 284, 251, 389, 356, 454, 323, 361, 288, 397, 365, 379, 378, 400, 377, 152, 148, 176, 149,
  150, 136, 172, 58, 132, 93, 234, 127, 162, 21, 54, 103, 67, 109]
const MIN_BASELINE_FRAMES = 12 // 3 s at the 4 fps floor above; fewer (GPU still starting) is too thin to be this person's baseline

export type VisionStatus = 'idle' | 'loading' | 'ready' | 'unavailable'

interface State {
  status: VisionStatus
  base: Baseline | null
  baseFrames: number // frames the baseline was taken from
  capture: { progress: number; faceRatio: number } | null // while the face guide takes the baseline (0-1)
}

const IDLE: State = { status: 'idle', base: null, baseFrames: 0, capture: null }
let state: State = IDLE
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

// Live frames for drawing on screen (the face outline on the face guide): points are 0-1 of the video frame
export interface Point {
  x: number
  y: number
}
export interface LiveFrame {
  frame: Frame
  oval: Point[] | null
  shoulders: [Point, Point] | null
  away: boolean | null // null until there is a baseline
  tilted: boolean | null // posture for the face guide (guideTilted), null until there is a baseline
  width: number // video size, to map the points onto the shown video
  height: number
}
const liveListeners = new Set<(f: LiveFrame) => void>()

// Draws get every analysed frame (no React re-render); returns the unsubscribe
export function watchLive(cb: (f: LiveFrame) => void): () => void {
  liveListeners.add(cb)
  void ensureRunning()
  return () => liveListeners.delete(cb)
}

// The frame loop: one hidden <video> on the shared camera stream. It analyses frames only while someone needs them:
// an answer or a baseline (sinks), the face-guide outline (liveListeners) or the hidden check panel.
let video: HTMLVideoElement | null = null
let running = false
let sinks: Frame[][] = []

// Callers that arrive while the models load (the face guide, its outline, the check panel) share one start; starting
// one loop each ran the models two or three times per frame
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
    // the camera closed or changed: stop; the next user of the loop starts a new one
    if (getCamera().stream !== stream || !hasVideo(stream)) {
      if (video === v) running = false // a newer loop on the new stream keeps running
      return
    }
    const now = performance.now()
    if (now >= nextAt && v.currentTime !== lastTime && (sinks.length || liveListeners.size || debug.on)) {
      lastTime = v.currentTime
      const t = now
      try {
        const face = m.face.detectForVideo(v, t)
        if (n++ % POSE_EVERY === 0) pose = m.pose.detectForVideo(v, t)
        const f = features(face, pose, v.videoWidth, v.videoHeight, t)
        sinks.forEach((s) => s.push(f))
        const away = state.base ? isAway(f, state.base) : null
        if (capture) showCapture(t)
        if (liveListeners.size) {
          const lm = face.faceLandmarks?.[0]
          const pl = pose?.landmarks?.[0]
          const live: LiveFrame = {
            frame: f, away, tilted: away === null ? null : guideTilted(f, away), width: v.videoWidth, height: v.videoHeight,
            oval: lm ? FACE_OVAL.map((i) => ({ x: lm[i].x, y: lm[i].y })) : null,
            shoulders: f.pose && pl ? [{ x: pl[11].x, y: pl[11].y }, { x: pl[12].x, y: pl[12].y }] : null,
          }
          liveListeners.forEach((l) => l(live))
        }
        // the first frames set up the GPU (seconds); an outlier like that would hold the next frame back for long
        const spent = performance.now() - t
        if (n > WARMUP_FRAMES && spent < MAX_GAP_MS) cost = cost ? cost * 0.8 + spent * 0.2 : spent
        if (debug.on) showDebugFrame(f, t, away, cost)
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
  const summary = frames && whole ? summarize(frames, state.base) : null
  setDebug({ last: summary, lastAt: Date.now(), tally: null })
  return summary
}

export function cancelAnswer() {
  if (answerFrames) sinks = sinks.filter((s) => s !== answerFrames)
  answerFrames = null
  answerStream = null
  answerHidden = false
}

// The face-guide step: about 3 s of looking at the screen becomes this person's baseline. Its progress is in
// state.capture so the screen can draw it.
let capture: { start: number; frames: Frame[]; shownAt: number } | null = null

function showCapture(t: number) {
  if (!capture || t - capture.shownAt < 100) return
  capture.shownAt = t
  const faced = capture.frames.filter((f) => f.face).length
  set({ capture: { progress: Math.min(1, (t - capture.start) / BASELINE_MS), faceRatio: capture.frames.length ? faced / capture.frames.length : 0 } })
}

// 'tilted': the shoulders or the head leaned during the capture, so it is not kept (features.ts baselineTilted)
export async function captureBaseline(): Promise<'ok' | 'no-face' | 'tilted' | 'unavailable'> {
  if (!(await ensureRunning())) return 'unavailable'
  const frames: Frame[] = []
  // a new baseline changes what counts as away, so the check panel's away count starts over with it
  resetAwayCount()
  capture = { start: performance.now(), frames, shownAt: 0 }
  set({ capture: { progress: 0, faceRatio: 0 } })
  sinks.push(frames)
  await new Promise((r) => window.setTimeout(r, BASELINE_MS))
  sinks = sinks.filter((s) => s !== frames)
  capture = null
  set({ capture: null })
  const faced = frames.filter((f) => f.face).length
  if (frames.length < MIN_BASELINE_FRAMES || faced / frames.length < MIN_FACE_RATIO) return 'no-face'
  if (baselineTilted(frames)) return 'tilted'
  set({ base: baseline(frames), baseFrames: faced })
  return 'ok'
}

// A new interview starts without the earlier one's baseline
export const clearBaseline = () => set({ base: null, baseFrames: 0 })

// Hidden check view for trying the numbers with a real face (5 taps on the face-guide camera, components/VisionDebug).
// While it is on the loop analyses every frame, not only during answers; the view updates 5 times a second.
export type Mark = 'front' | 'away' | 'none' // none: no face
export interface VisionDebug {
  on: boolean
  fps: number
  frame: Frame | null // the latest frame
  away: boolean | null // its judgement; null before the face guide sets a baseline
  dev: ReturnType<typeof deviations> // how far it is from the baseline on each check
  ms: number // smoothed analysis time per frame (Face + Pose on the main thread)
  awayCount: number // away runs of THRESHOLDS.awayMinMs or more since the panel opened (or was reset), as summarize() counts
  posture: ReturnType<typeof postureOf> // the latest frame's shoulder line and head lean (v2)
  tilted: boolean // whether that posture counts as tilted
  history: { t: number; mark: Mark }[] // the last 10 s, for the strip
  answerFrames: number // frames gathered for the answer being recorded
  tally: VisionSummary | null // the summary so far while an answer is recorded
  last: VisionSummary | null // what the last answer uploaded (null: none, e.g. no camera or it went away)
  lastAt: number | null
}

const HISTORY_MS = 10_000
const DEBUG_OFF: VisionDebug = {
  on: false, fps: 0, frame: null, away: null, dev: null, ms: 0, awayCount: 0, posture: null, tilted: false, history: [], answerFrames: 0, tally: null, last: null, lastAt: null,
}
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
let awayFrom: number | null = null
let history: { t: number; mark: Mark }[] = []
let awayCount = 0
let counted = false // the current away run was already counted
function showDebugFrame(f: Frame, t: number, away: boolean | null, ms: number) {
  fpsFrames++
  if (t - fpsFrom >= 1000) {
    setDebug({ fps: Math.round((fpsFrames * 1000) / (t - fpsFrom)) })
    fpsFrames = 0
    fpsFrom = t
  }
  const mark: Mark = !f.face ? 'none' : away ? 'away' : 'front'
  history.push({ t, mark })
  while (history.length && t - history[0].t > HISTORY_MS) history.shift()
  // a run counts once it has lasted 1.5 s; one facing frame ends it (summarize() counts the same way)
  if (away || !f.face) {
    awayFrom ??= t
    if (!counted && t - awayFrom >= THRESHOLDS.awayMinMs) {
      counted = true
      awayCount++
    }
  } else {
    awayFrom = null
    counted = false
  }
  if (t - shownAt < 200) return
  shownAt = t
  const posture = postureOf(f)
  setDebug({
    frame: f, away, dev: state.base ? deviations(f, state.base) : null, ms: Math.round(ms), awayCount, posture, tilted: isTilted(f),
    history: [...history], answerFrames: answerFrames?.length ?? 0,
    tally: answerFrames?.length ? summarize(answerFrames, state.base) : null,
  })
}

// The panel's "다시 세기": counting starts over from now
export function resetAwayCount() {
  awayCount = 0
  counted = awayFrom !== null
  setDebug({ awayCount: 0 })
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
  history = []
  awayFrom = null
  awayCount = 0
  counted = false
  capture = null
  sinks = []
  starting = null
  liveListeners.clear()
  answerFrames = null
  answerStream = null
  running = false
  video = null
  models = null
  state = IDLE
  listeners.forEach((l) => l())
}
