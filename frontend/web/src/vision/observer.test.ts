import { FaceLandmarker } from '@mediapipe/tasks-vision'
import { afterEach, beforeEach, expect, test, vi } from 'vitest'
import { closeCamera, getCamera, openCamera, resetCamera } from './camera'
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

test('a camera answered after leaving the screen is stopped, not left on (StrictMode mounts twice)', async () => {
  const first = fakeCamera()
  let answerFirst: (s: MediaStream) => void = () => {}
  vi.mocked(navigator.mediaDevices.getUserMedia)
    .mockReturnValueOnce(new Promise<MediaStream>((r) => (answerFirst = r)))
  const stop = vi.spyOn(first.stream.getTracks()[0], 'stop')
  const asking = openCamera()
  closeCamera() // the screen unmounts while the browser is still asking
  const second = await openCamera()
  answerFirst(first.stream as unknown as MediaStream)
  await asking
  expect(stop).toHaveBeenCalled()
  expect(getCamera()).toMatchObject({ status: 'on', stream: second })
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

test('an answer during which the tab was hidden gets no summary (analysis stops in a hidden tab)', async () => {
  await recordWhileOn()
  const hidden = vi.spyOn(document, 'hidden', 'get').mockReturnValue(true)
  document.dispatchEvent(new Event('visibilitychange'))
  hidden.mockReturnValue(false)
  document.dispatchEvent(new Event('visibilitychange'))
  expect(endAnswer()).toBeNull()
})

test('a baseline from too few frames is not taken (the GPU was still starting)', async () => {
  let calls = 0
  const faceResult = { facialTransformationMatrixes: [{ data: [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1] }], faceBlendshapes: [{ categories: [] }] }
  // only the first 3 frames are analysed in time; the rest fail like a model that is still warming up
  const detectForVideo = () => {
    if (calls++ >= 3) throw new Error('not ready')
    return faceResult
  }
  vi.mocked(FaceLandmarker.createFromOptions).mockResolvedValueOnce({ detectForVideo } as unknown as FaceLandmarker)
  await openCamera()
  expect(await captureBaseline()).toBe('no-face')
  expect(getVision().base).toBeNull()
}, 10_000)
