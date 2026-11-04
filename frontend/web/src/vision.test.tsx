import { act, cleanup, render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, expect, test, vi } from 'vitest'
import App from './App'
import { endSession, submitAnswer } from './api/client'
import { finishSession, resetSession } from './session'
import { getCamera } from './vision/camera'
import { beginAnswer, clearBaseline, endAnswer } from './vision/observer'

// F10-2 on the real screens: the camera on the preparation and interview screens, and the vision summary riding on the
// answer upload. The MediaPipe observer and the upload are replaced; the rest runs in mock mode like App.test.tsx.
vi.mock('./api/client', async (original) => ({
  ...(await original<typeof import('./api/client')>()),
  submitAnswer: vi.fn(),
  endSession: vi.fn(),
}))
vi.mock('./vision/observer', async (original) => ({
  ...(await original<typeof import('./vision/observer')>()),
  beginAnswer: vi.fn(),
  endAnswer: vi.fn(),
  cancelAnswer: vi.fn(),
  clearBaseline: vi.fn(),
}))

class FakeRecorder {
  mimeType = 'audio/webm'
  state = 'inactive'
  ondataavailable: (e: { data: Blob }) => void = () => {}
  onstop: () => void = () => {}
  start() {
    this.state = 'recording'
  }
  stop() {
    this.state = 'inactive'
    this.ondataavailable({ data: new Blob(['x']) })
    this.onstop()
  }
}

const SUMMARY = { gaze: { front_ratio: 0.9, away_count: 0 }, posture: { shoulder_tilt_deg: 1.2 }, face_ratio: 1, seconds: 12.3, module: 'v1' }
// audio and video asks both succeed unless the test says the camera is refused
const media = (cameraRefused = false) =>
  vi.fn((c: MediaStreamConstraints) => (c.video && cameraRefused ? Promise.reject(new Error('denied')) : Promise.resolve({ getTracks: () => [] })))

beforeEach(() => {
  window.scrollTo = vi.fn()
  vi.stubEnv('VITE_USE_MOCK', 'true')
  vi.stubGlobal('MediaRecorder', FakeRecorder)
  vi.stubGlobal('navigator', { mediaDevices: { getUserMedia: media() } })
  vi.mocked(submitAnswer).mockResolvedValue()
  vi.mocked(endAnswer).mockReturnValue(SUMMARY)
})
afterEach(() => {
  cleanup()
  location.hash = ''
  resetSession()
  vi.unstubAllEnvs()
  vi.unstubAllGlobals()
  vi.clearAllMocks()
})

const pdf = () => new File(['%PDF-1.4'], 'resume.pdf', { type: 'application/pdf' })

async function startInterview(mode: RegExp) {
  render(<App />)
  const user = userEvent.setup()
  await user.upload(screen.getByLabelText('PDF 파일'), pdf())
  await screen.findByLabelText(/AI로 보낼 이력서 텍스트/)
  await user.type(screen.getByLabelText(/원티드 공고 링크/), '12345')
  await user.click(screen.getByRole('button', { name: '면접 설정으로' }))
  await user.click(await screen.findByLabelText(mode))
  await user.click(screen.getByRole('button', { name: '준비 시작' }))
  await screen.findByRole('heading', { name: '환경 체크' })
  act(() => {
    location.hash = '#/prepare/routine'
  })
  await waitFor(() => expect(location.hash).toBe('#/prepare/routine'))
  await user.click(await screen.findByRole('button', { name: '면접 시작' }, { timeout: 4000 }))
  return user
}

test('the environment check shows my camera and asks for video', async () => {
  location.hash = '#/prepare'
  render(<App />)
  // "카메라 켜는 중" first, then the video once the browser hands over the stream
  await waitFor(() => expect(screen.getByLabelText('카메라 미리보기')).toBeInstanceOf(HTMLVideoElement))
  expect(screen.getByText('확인 완료')).toBeTruthy()
  expect(vi.mocked(navigator.mediaDevices.getUserMedia).mock.calls.some(([c]) => !!c?.video)).toBe(true)
})

test('a refused camera says so and the interview still goes on without it', async () => {
  vi.stubGlobal('navigator', { mediaDevices: { getUserMedia: media(true) } })
  location.hash = '#/prepare'
  const { unmount } = render(<App />)
  // the status chip says it is off, the video slot says why
  expect(await screen.findByText('카메라 꺼짐')).toBeTruthy()
  expect(screen.getByText('카메라가 차단돼 있어요')).toBeTruthy()
  expect(screen.getByText(/카메라 없이도 면접은 진행돼요/)).toBeTruthy()
  unmount()
})

test('a retry the browser refuses at once says so, by reason, instead of looking like nothing happened', async () => {
  const busy = Object.assign(new Error('in use'), { name: 'NotReadableError' })
  const ask = vi.fn((c: MediaStreamConstraints) => (c.video ? Promise.reject(busy) : Promise.resolve({ getTracks: () => [] })))
  vi.stubGlobal('navigator', { mediaDevices: { getUserMedia: ask } })
  location.hash = '#/prepare'
  render(<App />)
  expect(await screen.findByText('다른 프로그램이 카메라를 쓰고 있어요')).toBeTruthy()
  expect(screen.queryByText(/다시 켜지 못했어요/)).toBeNull() // nothing was retried yet
  await userEvent.click(screen.getByRole('button', { name: '카메라 다시 켜기' }))
  expect(await screen.findByText(/다시 켜지 못했어요\. 카메라를 쓰는 프로그램/)).toBeTruthy()
  expect(screen.queryByText(/주소창/)).toBeNull() // the address bar cannot help when another app holds the camera
  ask.mockImplementation((c) => (c.video ? Promise.reject(Object.assign(new Error('no'), { name: 'NotAllowedError' })) : Promise.resolve({ getTracks: () => [] })))
  await userEvent.click(screen.getByRole('button', { name: '카메라 다시 켜기' }))
  expect(await screen.findByText(/다시 켜지 못했어요\. 브라우저가 카메라를 막고 있어요/)).toBeTruthy()
})

test('a refused camera can be turned back on from the slot without reloading', async () => {
  const ask = media(true)
  vi.stubGlobal('navigator', { mediaDevices: { getUserMedia: ask } })
  location.hash = '#/prepare'
  render(<App />)
  const again = await screen.findByRole('button', { name: '카메라 다시 켜기' })
  ask.mockImplementation(() => Promise.resolve({ getTracks: () => [] }))
  await userEvent.click(again)
  await waitFor(() => expect(screen.getByLabelText('카메라 미리보기')).toBeInstanceOf(HTMLVideoElement))
  expect(screen.getByText('확인 완료')).toBeTruthy()
})

test('a camera that stops during the interview says so and offers to turn it back on', async () => {
  let unplug = () => {}
  const track = { readyState: 'live', stop() {}, addEventListener: (_: string, f: () => void) => (unplug = f) }
  vi.stubGlobal('navigator', {
    mediaDevices: { getUserMedia: vi.fn((c: MediaStreamConstraints) => Promise.resolve(c.video ? { getTracks: () => [track], getVideoTracks: () => [track] } : { getTracks: () => [] })) },
  })
  vi.spyOn(window.HTMLMediaElement.prototype, 'play').mockResolvedValue()
  location.hash = '#/prepare'
  render(<App />)
  await waitFor(() => expect(screen.getByLabelText('카메라 미리보기')).toBeInstanceOf(HTMLVideoElement))
  act(() => {
    track.readyState = 'ended'
    unplug()
  })
  expect(await screen.findByText('카메라가 꺼졌어요')).toBeTruthy()
  expect(screen.getByText(/다시 켜면 다음 답변부터/)).toBeTruthy()
  expect(screen.getByRole('button', { name: '카메라 다시 켜기' })).toBeTruthy()
})

test('an answer carries the vision summary gathered while it was recorded', async () => {
  const user = await startInterview(/실전용/)
  await waitFor(() => expect(screen.getByLabelText('내 얼굴 미리보기')).toBeInstanceOf(HTMLVideoElement))
  await user.click(await screen.findByRole('button', { name: '시작하기' }))
  expect(beginAnswer).toHaveBeenCalledTimes(1)
  await user.click(await screen.findByRole('button', { name: '답변 완료하고 다음 질문' }))
  await waitFor(() => expect(submitAnswer).toHaveBeenCalledTimes(1))
  expect(vi.mocked(submitAnswer).mock.calls[0][3]).toEqual(SUMMARY)
})

test('without a camera the answer is uploaded with no vision', async () => {
  vi.mocked(endAnswer).mockReturnValue(null)
  const user = await startInterview(/실전용/)
  await user.click(await screen.findByRole('button', { name: '시작하기' }))
  await user.click(await screen.findByRole('button', { name: '답변 완료하고 다음 질문' }))
  await waitFor(() => expect(submitAnswer).toHaveBeenCalledTimes(1))
  expect(vi.mocked(submitAnswer).mock.calls[0][3]).toBeNull()
})

test('leaving the interview screen from the header turns the camera off', async () => {
  const track = { readyState: 'live', stop: vi.fn(), addEventListener: () => {} }
  const stream = { getTracks: () => [track], getVideoTracks: () => [track] }
  vi.stubGlobal('navigator', { mediaDevices: { getUserMedia: vi.fn((c: MediaStreamConstraints) => Promise.resolve(c.video ? stream : { getTracks: () => [] })) } })
  vi.spyOn(window.HTMLMediaElement.prototype, 'play').mockResolvedValue()
  const user = await startInterview(/실전용/)
  await waitFor(() => expect(screen.getByLabelText('내 얼굴 미리보기')).toBeInstanceOf(HTMLVideoElement))
  expect(track.stop).not.toHaveBeenCalled()
  await user.click(screen.getByRole('link', { name: '나가기' }))
  await waitFor(() => expect(track.stop).toHaveBeenCalled())
})

test('starting a new interview drops the earlier facing baseline', async () => {
  await startInterview(/실전용/)
  expect(clearBaseline).toHaveBeenCalledTimes(1)
})

test('a failed session end leaves the camera on, not stuck on "turning on"', async () => {
  vi.spyOn(window.HTMLMediaElement.prototype, 'play').mockResolvedValue()
  await startInterview(/실전용/)
  vi.mocked(endSession).mockRejectedValueOnce(new Error('server down'))
  await expect(finishSession()).rejects.toThrow()
  expect(getCamera().status).toBe('on')
})
