import { FaceLandmarker } from '@mediapipe/tasks-vision'
import { afterEach, beforeEach, expect, test, vi } from 'vitest'
import { getCamera, openCamera, resetCamera } from './camera'
import { beginAnswer, captureBaseline, endAnswer, getVision, resetVision, toggleVisionDebug, watchLive } from './observer'

// MediaPipe is replaced: the models "load" at once and see no face. What is checked is when an answer gets a summary.
vi.mock('@mediapipe/tasks-vision', () => {
  const make = () => ({ createFromOptions: vi.fn().mockResolvedValue({ detectForVideo: () => ({}) }) })
  return { FilesetResolver: { forVisionTasks: vi.fn().mockResolvedValue({}) }, FaceLandmarker: make(), PoseLandmarker: make() }
})

// A camera stream whose video track can end, like an unplugged webcam
function fakeCamera() {
  let onEnded = () => {}
  const track = { readyState: 'live', stop() {}, addEventListener: (_: string, f: () => void) => (onEnded = f) }
  const stream = { getTracks: () => [track], getVideoTracks: () => [track] }
  return { stream, unplug: () => ((track.readyState = 'ended'), onEnded()) }
}

let cam: ReturnType<typeof fakeCamera>
beforeEach(() => {
  cam = fakeCamera()
  vi.stubGlobal('navigator', { mediaDevices: { getUserMedia: vi.fn().mockResolvedValue(cam.stream) } })
  vi.stubGlobal('requestAnimationFrame', (cb: FrameRequestCallback) => window.setTimeout(() => cb(0), 5))
  vi.spyOn(window.HTMLMediaElement.prototype, 'play').mockResolvedValue()
})
afterEach(() => {
  resetVision()
  resetCamera()
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
})

async function recordWhileOn() {
  await openCamera()
  beginAnswer()
  await vi.waitFor(() => expect(getVision().status).toBe('ready'))
  await new Promise((r) => window.setTimeout(r, 30)) // a few frames
}

test('an answer recorded with the camera on gets a summary', async () => {
  await recordWhileOn()
  expect(endAnswer()).toMatchObject({ module: 'v2', face_ratio: 0 })
})

test('an answer during which the camera went away gets no summary (it saw only part of it)', async () => {
  await recordWhileOn()
  cam.unplug()
  expect(getCamera().status).toBe('lost')
  expect(endAnswer()).toBeNull()
})

test('callers arriving while the models load share one frame loop', async () => {
  const create = vi.spyOn(document, 'createElement')
  await openCamera()
  // all four users of the loop at once: the face guide, its outline, an answer and the check panel
  void captureBaseline()
  const stop = watchLive(() => {})
  beginAnswer()
  toggleVisionDebug()
  await vi.waitFor(() => expect(getVision().status).toBe('ready'))
  expect(create.mock.calls.filter(([tag]) => tag === 'video')).toHaveLength(1)
  stop()
})

test('without a camera an answer has no summary', async () => {
  beginAnswer()
  expect(endAnswer()).toBeNull()
})

test('a failed model download is tried again on the next answer', async () => {
  vi.mocked(FaceLandmarker.createFromOptions).mockRejectedValueOnce(new Error('offline')) // model file not reachable
  await openCamera()
  beginAnswer()
  await vi.waitFor(() => expect(getVision().status).toBe('unavailable'))
  endAnswer()
  beginAnswer()
  await vi.waitFor(() => expect(getVision().status).toBe('ready'))
})
