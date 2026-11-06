import { act, cleanup, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, expect, test, vi } from 'vitest'
import App from './App'
import { endSession, submitAnswer } from './api/client'
import { mockAnswer } from './api/mock'
import { finishSession, resetSession } from './session'
import { getCamera } from './vision/camera'
import { beginAnswer, captureBaseline, clearBaseline, endAnswer } from './vision/observer'

// F10-2 on the real screens: the camera on the preparation and interview screens, and the vision summary riding on the
// answer upload. The MediaPipe observer and the upload are replaced; the rest runs in mock mode like App.test.tsx.
vi.mock('./api/client', async (original) => ({
  ...(await original<typeof import('./api/client')>()),
  submitAnswer: vi.fn(),
  endSession: vi.fn(),
}))
vi.mock('./vision/observer', async (original) => {
  const real = await original<typeof import('./vision/observer')>()
  return {
    ...real,
    captureBaseline: vi.fn(real.captureBaseline), // the real one unless a test says how the capture ends
    beginAnswer: vi.fn(),
    endAnswer: vi.fn(),
    cancelAnswer: vi.fn(),
    clearBaseline: vi.fn(),
  }
})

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

const SUMMARY = { gaze: { front_ratio: 0.9, away_count: 0 }, posture: { shoulder_tilt_deg: 1.2, head_tilt_deg: 1, tilted_ratio: 0.1 }, face_ratio: 1, seconds: 12.3, module: 'v2' }
// audio and video asks both succeed unless the test says the camera is refused
const media = (cameraRefused = false) =>
  vi.fn((c: MediaStreamConstraints) => (c.video && cameraRefused ? Promise.reject(new Error('denied')) : Promise.resolve({ getTracks: () => [] })))

beforeEach(() => {
  window.scrollTo = vi.fn()
  vi.stubEnv('VITE_USE_MOCK', 'true')
  vi.stubGlobal('MediaRecorder', FakeRecorder)
  vi.stubGlobal('navigator', { mediaDevices: { getUserMedia: media() } })
  vi.mocked(submitAnswer).mockResolvedValue(mockAnswer(1))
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

// F10-3: the answer response's vision shows in the feedback dialog and the real-mode report
test('practice feedback shows this attempt\'s gaze and posture with a guide', async () => {
  vi.mocked(submitAnswer).mockImplementation(async (_s, _q, _a, vision) => mockAnswer(1, vision ?? null))
  const user = await startInterview(/연습용/)
  await user.click(await screen.findByRole('button', { name: '시작하기' }))
  await user.click(await screen.findByRole('button', { name: '답변 완료' }))
  await screen.findByRole('dialog', { name: '답변 피드백' })
  expect(screen.getByText('정면 응시 90% · 시선 이탈 0회')).toBeTruthy()
  expect(screen.getByText('어깨 수평 기울기 1.2° · 머리 기울기 1° · 기운 시간 10%')).toBeTruthy()
  expect(screen.getByText('화면 속 면접관을 잘 보며 말했어요.')).toBeTruthy()
})

test('the real-mode report shows gaze and posture over the five answers', async () => {
  vi.mocked(submitAnswer).mockImplementation(async (_s, _q, _a, vision) => mockAnswer(1, vision ?? null))
  const user = await startInterview(/실전용/)
  for (let n = 1; n <= 5; n++) {
    await screen.findByText(`질문 ${n} / 5`)
    await user.click(await screen.findByRole('button', { name: '시작하기' }))
    await user.click(await screen.findByRole('button', { name: n === 5 ? '답변 완료하고 면접 마치기' : '답변 완료하고 다음 질문' }))
  }
  await screen.findByRole('heading', { level: 1, name: '면접이 끝났어요' })
  act(() => {
    location.hash = '#/report'
  })
  expect(await screen.findByText('정면 응시 평균 90% · 시선 이탈 0회')).toBeTruthy()
  expect(screen.getByText('어깨 수평 기울기 최대 1.2° · 머리 기울기 최대 1° · 기운 시간 최대 10%')).toBeTruthy()
})

test('five taps on the face-guide camera open the hidden check panel; four do not', async () => {
  location.hash = '#/prepare/face'
  render(<App />)
  const user = userEvent.setup()
  await waitFor(() => expect(screen.getByLabelText('정면 안내 카메라 미리보기')).toBeInstanceOf(HTMLVideoElement))
  const camera = screen.getByLabelText('정면 안내 카메라 미리보기')
  for (let i = 0; i < 4; i++) await user.click(camera)
  expect(screen.queryByLabelText('영상 관찰 확인 패널')).toBeNull()
  await user.click(camera)
  const panel = await screen.findByLabelText('영상 관찰 확인 패널')
  expect(panel.textContent).toContain('마지막 답변 요약')
  await user.click(screen.getByRole('button', { name: '닫기' }))
  expect(screen.queryByLabelText('영상 관찰 확인 패널')).toBeNull()
})

test('taps on "카메라 다시 켜기" never open the hidden panel; only the live camera image counts', async () => {
  vi.stubGlobal('navigator', { mediaDevices: { getUserMedia: media(true) } })
  location.hash = '#/prepare/face'
  render(<App />)
  const user = userEvent.setup()
  // the slot is redrawn after each press (asking, then refused again), so the button is found anew each time
  for (let i = 0; i < 6; i++) await user.click(await screen.findByRole('button', { name: '카메라 다시 켜기' }))
  await user.click(await screen.findByText('카메라가 차단돼 있어요'))
  expect(screen.queryByLabelText('영상 관찰 확인 패널')).toBeNull()
})

test('a baseline taken while sitting tilted is not kept: the face guide asks to sit straight and fit again', async () => {
  vi.mocked(captureBaseline).mockResolvedValueOnce('tilted')
  location.hash = '#/prepare/face'
  render(<App />)
  expect(await screen.findByText(/자세가 기울어 있어 정면 기준으로 잡지 않았어요/)).toBeTruthy()
  expect(screen.getByRole('button', { name: '다시 맞추기' })).toBeTruthy()
})

test('in the interview a failed retry shows its hint as a toast, not squeezed into the small corner view', async () => {
  vi.stubGlobal('navigator', { mediaDevices: { getUserMedia: media(true) } })
  const user = await startInterview(/실전용/)
  const pip = await screen.findByRole('group', { name: '내 얼굴 미리보기' })
  await user.click(within(pip).getByRole('button', { name: '카메라 다시 켜기' }))
  const hint = await screen.findByText(/다시 켜지 못했어요/)
  expect(hint.closest('.toast')).toBeTruthy()
  expect(pip.contains(hint)).toBe(false)
  await user.click(screen.getByRole('button', { name: '안내 닫기' }))
  expect(screen.queryByText(/다시 켜지 못했어요/)).toBeNull()
  await user.click(within(pip).getByRole('button', { name: '카메라 다시 켜기' }))
  expect(await screen.findByText(/다시 켜지 못했어요/)).toBeTruthy() // the next failed retry shows it again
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

test('leaving a preparation step from the header turns the camera off too', async () => {
  const track = { readyState: 'live', stop: vi.fn(), addEventListener: () => {} }
  const stream = { getTracks: () => [track], getVideoTracks: () => [track] }
  vi.stubGlobal('navigator', { mediaDevices: { getUserMedia: vi.fn(() => Promise.resolve(stream)) } })
  vi.spyOn(window.HTMLMediaElement.prototype, 'play').mockResolvedValue()
  location.hash = '#/prepare/face'
  render(<App />)
  await waitFor(() => expect(screen.getByLabelText('정면 안내 카메라 미리보기')).toBeInstanceOf(HTMLVideoElement))
  await userEvent.setup().click(screen.getByRole('link', { name: '나가기' }))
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

test('the camera stays on through practice -> instant feedback and turns off on a screen without it', async () => {
  location.hash = '#/prepare/face'
  render(<App />)
  await waitFor(() => expect(getCamera().status).toBe('on'))
  for (const route of ['practice', 'practice/feedback', 'practice']) {
    act(() => {
      location.hash = `#/${route}`
    })
    await waitFor(() => expect(location.hash).toBe(`#/${route}`))
    expect(getCamera().status).toBe('on')
  }
  act(() => {
    location.hash = '#/report'
  })
  await waitFor(() => expect(getCamera().status).toBe('off'))
})
