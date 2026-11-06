import { act, cleanup, render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, expect, test, vi } from 'vitest'
import App from './App'
import { endSession, fetchQuestionAudio, fetchQuestionReport, HttpError, submitAnswer } from './api/client'
import { mockAnswer, mockQuestionReport } from './api/mock'
import { resetSession } from './session'
import { watchVoice } from './silence'

// F2-6 review: the guides for a silent answer and a failed question audio (PRD 5), on the real screens.
// Only the question audio, the upload and the silence watch are replaced; the rest runs in mock mode like App.test.tsx.
vi.mock('./api/client', async (original) => ({
  ...(await original<typeof import('./api/client')>()),
  endSession: vi.fn(),
  fetchQuestionAudio: vi.fn(),
  fetchQuestionReport: vi.fn(),
  submitAnswer: vi.fn(),
}))
vi.mock('./silence', async (original) => ({
  ...(await original<typeof import('./silence')>()),
  watchVoice: vi.fn(),
}))

// jsdom has no MediaRecorder; stop() fires onstop like a real recorder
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

beforeEach(() => {
  window.scrollTo = vi.fn()
  vi.stubEnv('VITE_USE_MOCK', 'true')
  vi.stubGlobal('MediaRecorder', FakeRecorder)
  vi.stubGlobal('navigator', {
    mediaDevices: { getUserMedia: vi.fn().mockResolvedValue({ getTracks: () => [] }) },
  })
  vi.mocked(fetchQuestionAudio).mockResolvedValue('')
  vi.mocked(submitAnswer).mockResolvedValue(mockAnswer(1))
  vi.mocked(watchVoice).mockReturnValue(() => {})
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

// Upload → setup → "준비 시작" (creates the mock session) → straight to the last preparation step (as in App.test.tsx)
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

test('silent answer: nothing is uploaded and the guide asks to answer again', async () => {
  // the silence watch reports 10 s without any voice
  vi.mocked(watchVoice).mockImplementation((_stream, _ms, onSilence) => {
    window.setTimeout(() => onSilence(false), 0)
    return () => {}
  })
  const user = await startInterview(/연습용/)
  await user.click(await screen.findByRole('button', { name: '시작하기' }))
  expect((await screen.findByRole('alert')).textContent).toContain('목소리가 들리지 않았어요')
  expect(submitAnswer).not.toHaveBeenCalled()
  expect(screen.getByRole('button', { name: '시작하기' })).toBeTruthy()
})

test('server finds no speech (422 EMPTY_SPEECH): its message is shown and only recording again is offered', async () => {
  vi.mocked(submitAnswer).mockRejectedValue(new HttpError(422, '말소리를 인식하지 못했습니다.'))
  const user = await startInterview(/실전용/)
  await user.click(await screen.findByRole('button', { name: '시작하기' }))
  await user.click(await screen.findByRole('button', { name: '답변 완료하고 다음 질문' }))
  expect((await screen.findByRole('alert')).textContent).toContain('말소리를 인식하지 못했습니다')
  expect(screen.getByText('질문 1 / 5')).toBeTruthy()
  expect(screen.getByRole('button', { name: '다시 녹음' })).toBeTruthy()
  expect(screen.queryByRole('button', { name: '다시 올리기' })).toBeNull()
})

test('a server failure (502 STT_FAILED) keeps the recording for another upload', async () => {
  vi.mocked(submitAnswer).mockRejectedValue(new HttpError(502, '답변을 글로 옮기지 못했습니다.'))
  const user = await startInterview(/연습용/)
  await user.click(await screen.findByRole('button', { name: '시작하기' }))
  await user.click(await screen.findByRole('button', { name: '답변 완료' }))
  expect(await screen.findByRole('button', { name: '다시 올리기' })).toBeTruthy()
})

test('ending the practice: a failure stays on the feedback, a session already ended moves on', async () => {
  vi.mocked(endSession).mockRejectedValueOnce(new HttpError(503, '잠시 저장소에 연결하지 못했습니다.'))
  vi.mocked(endSession).mockRejectedValueOnce(new HttpError(409, '이미 종료된 세션입니다.'))
  const user = await startInterview(/연습용/)
  await user.click(await screen.findByRole('button', { name: '시작하기' }))
  await user.click(await screen.findByRole('button', { name: '답변 완료' }))
  await user.click(await screen.findByRole('button', { name: '연습 마치기' }))
  expect((await screen.findByRole('alert')).textContent).toContain('저장소에 연결하지 못했습니다')
  await user.click(screen.getByRole('button', { name: '연습 마치기' }))
  expect(await screen.findByRole('heading', { level: 1, name: '오늘 연습을 마쳤어요' })).toBeTruthy()
})

test('the question report shows a failure and tries again', async () => {
  vi.mocked(fetchQuestionReport).mockRejectedValueOnce(new HttpError(502, '리포트를 만들지 못했습니다.'))
  vi.mocked(fetchQuestionReport).mockResolvedValueOnce(mockQuestionReport('q1', 1))
  const user = await startInterview(/연습용/)
  await user.click(await screen.findByRole('button', { name: '시작하기' }))
  await user.click(await screen.findByRole('button', { name: '답변 완료' }))
  await user.click(await screen.findByRole('link', { name: '질문 리포트 보기' }))
  expect((await screen.findByRole('alert')).textContent).toContain('리포트를 만들지 못했습니다')
  await user.click(screen.getByRole('button', { name: '다시 시도' }))
  expect(await screen.findByRole('img', { name: '시도별 내용 점수: 1회 2점' })).toBeTruthy()
})

test('an ended session takes no new answer when the user comes back to the question', async () => {
  const user = await startInterview(/연습용/)
  await user.click(await screen.findByRole('button', { name: '시작하기' }))
  await user.click(await screen.findByRole('button', { name: '답변 완료' }))
  await user.click(await screen.findByRole('button', { name: '연습 마치기' }))
  await screen.findByRole('heading', { level: 1, name: '오늘 연습을 마쳤어요' })
  act(() => {
    location.hash = '#/practice'
  })
  expect((await screen.findByRole('button', { name: '시작하기' }) as HTMLButtonElement).disabled).toBe(true)
  expect(screen.getByText(/이미 마친 연습이에요/)).toBeTruthy()
})

test('the question plays by itself only before its first answer', async () => {
  vi.mocked(fetchQuestionAudio).mockResolvedValue('blob:question')
  const user = await startInterview(/연습용/)
  const audio = () => screen.findByLabelText<HTMLAudioElement>('질문 음성')
  expect((await audio()).autoplay).toBe(true)
  await user.click(await screen.findByRole('button', { name: '시작하기' }))
  await user.click(await screen.findByRole('button', { name: '답변 완료' }))
  await user.click(await screen.findByRole('link', { name: '피드백을 닫고 같은 질문 화면에 머무르기' }))
  await screen.findByRole('button', { name: '시작하기' })
  expect((await audio()).autoplay).toBe(false)
  expect((screen.getByRole('button', { name: '질문 다시 듣기' }) as HTMLButtonElement).disabled).toBe(false)
})

test('question audio fails (TTS): the question stays readable with a text-only guide', async () => {
  vi.mocked(fetchQuestionAudio).mockRejectedValue(new Error('질문 음성을 만들지 못했습니다.'))
  await startInterview(/연습용/)
  expect(await screen.findByText('질문 음성을 불러오지 못했어요. 질문 글을 보고 답해 주세요.')).toBeTruthy()
  expect(screen.getByRole('heading', { level: 1, name: /장애 원인/ })).toBeTruthy()
  expect((screen.getByRole('button', { name: '질문 다시 듣기' }) as HTMLButtonElement).disabled).toBe(true)
  expect((screen.getByRole('button', { name: '시작하기' }) as HTMLButtonElement).disabled).toBe(false)
})
