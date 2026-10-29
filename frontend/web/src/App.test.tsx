import { cleanup, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, expect, test, vi } from 'vitest'
import App from './App'

// jsdom has no MediaRecorder; stop() fires onstop like a real recorder
class FakeRecorder {
  mimeType = 'audio/webm'
  ondataavailable: (e: { data: Blob }) => void = () => {}
  onstop: () => void = () => {}
  start() {}
  stop() {
    this.ondataavailable({ data: new Blob(['x']) })
    this.onstop()
  }
}

beforeEach(() => {
  vi.stubEnv('VITE_USE_MOCK', 'true')
  vi.stubGlobal('MediaRecorder', FakeRecorder)
  vi.stubGlobal('navigator', {
    mediaDevices: { getUserMedia: vi.fn().mockResolvedValue({ getTracks: () => [] }) },
  })
})
afterEach(() => {
  cleanup()
  vi.unstubAllEnvs()
  vi.unstubAllGlobals()
})

const button = (name: string) => screen.getByRole('button', { name }) as HTMLButtonElement
const pdf = () => new File(['%PDF-1.4'], 'resume.pdf', { type: 'application/pdf' })

// Setup screen (F1-5) with mock data: PDF, pasted posting, then start
async function startSession(mode?: RegExp) {
  const user = userEvent.setup()
  await user.upload(screen.getByLabelText('PDF 파일'), pdf())
  await screen.findByLabelText('AI로 보낼 이력서 텍스트')
  await user.click(screen.getByLabelText('텍스트 붙여넣기'))
  await user.type(screen.getByLabelText('공고 내용'), '가상 공고: AI 엔지니어')
  await user.click(button('다음: 면접 설정'))
  if (mode) await user.click(screen.getByLabelText(mode))
  await user.click(button('다음: 준비'))
  await user.click(await screen.findByRole('button', { name: '준비됐어요, 면접 시작' }))
}

test('setup shows the redacted resume and the chosen mode in the summary', async () => {
  const user = userEvent.setup()
  render(<App />)
  expect(button('다음: 면접 설정').disabled).toBe(true)
  await user.upload(screen.getByLabelText('PDF 파일'), pdf())
  expect(((await screen.findByLabelText('AI로 보낼 이력서 텍스트')) as HTMLTextAreaElement).value).toContain('[이메일]')
  await user.type(screen.getByLabelText(/원티드 공고 링크/), '12345')
  await user.click(button('다음: 면접 설정'))
  await user.click(screen.getByLabelText(/실전용/))
  expect(screen.getByText('실전용', { selector: 'dd' })).toBeTruthy()
})

test('next stays disabled when the confirmed resume text is too short', async () => {
  const user = userEvent.setup()
  render(<App />)
  await user.upload(screen.getByLabelText('PDF 파일'), pdf())
  const text = await screen.findByLabelText('AI로 보낼 이력서 텍스트')
  await user.type(screen.getByLabelText(/원티드 공고 링크/), '12345')
  expect(button('다음: 면접 설정').disabled).toBe(false)
  await user.clear(text)
  await user.type(text, '짧은 글')
  expect(button('다음: 면접 설정').disabled).toBe(true)
})

test('start shows the first question', async () => {
  render(<App />)
  await startSession()
  expect(await screen.findByText('1 / 5')).toBeTruthy()
})

test('record, upload and next question through to the end', async () => {
  render(<App />)
  await startSession()
  for (let n = 1; n <= 5; n++) {
    await screen.findByText(`${n} / 5`)
    await userEvent.click(screen.getByRole('button', { name: '답변 시작' }))
    await userEvent.click(await screen.findByRole('button', { name: '답변 끝내기' }))
    await userEvent.click(await screen.findByRole('button', { name: n === 5 ? '면접 종료' : '다음 질문' }))
  }
  expect(await screen.findByText(/면접이 끝났습니다/)).toBeTruthy()
})

test('mic permission denied shows a message and stays on the question', async () => {
  vi.stubGlobal('navigator', { mediaDevices: { getUserMedia: vi.fn().mockRejectedValue(new Error('denied')) } })
  render(<App />)
  await startSession()
  await userEvent.click(await screen.findByRole('button', { name: '답변 시작' }))
  expect((await screen.findByRole('alert')).textContent).toContain('마이크')
})

async function openReady() {
  const user = userEvent.setup()
  await user.upload(screen.getByLabelText('PDF 파일'), pdf())
  await screen.findByLabelText('AI로 보낼 이력서 텍스트')
  await user.type(screen.getByLabelText(/원티드 공고 링크/), '12345')
  await user.click(button('다음: 면접 설정'))
  await user.click(button('다음: 준비'))
  return user
}

test('ready routine shows the settings and can be skipped', async () => {
  render(<App />)
  const user = await openReady()
  expect(screen.getByRole('list', { name: '면접 설정' }).textContent).toContain('연습용')
  expect(screen.getByText('카메라 미리보기는 준비 중이에요')).toBeTruthy()
  await user.click(await screen.findByRole('button', { name: '루틴 건너뛰고 바로 시작' }))
  expect(await screen.findByText('1 / 5')).toBeTruthy()
})

test('going back from the ready routine keeps the entered documents', async () => {
  render(<App />)
  const user = await openReady()
  await user.click(button('나가기'))
  await user.click(button('서류 다시 올리기'))
  expect(((await screen.findByLabelText('AI로 보낼 이력서 텍스트')) as HTMLTextAreaElement).value).toContain('[이메일]')
})

test('mic test shows the permission guide when the mic is blocked', async () => {
  vi.stubGlobal('navigator', { mediaDevices: { getUserMedia: vi.fn().mockRejectedValue(new Error('denied')) } })
  render(<App />)
  const user = await openReady()
  await user.click(button('마이크 테스트'))
  expect((await screen.findByRole('alert')).textContent).toContain('자물쇠 아이콘')
})
