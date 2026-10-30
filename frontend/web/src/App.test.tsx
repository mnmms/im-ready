import { act, cleanup, render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, expect, test, vi } from 'vitest'
import App from './App'
import { SCREENS } from './screens'
import { getSession, resetSession } from './session'
import { SCREEN_TASKS } from './tasks'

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
})
afterEach(() => {
  cleanup()
  location.hash = ''
  resetSession()
  vi.unstubAllEnvs()
  vi.unstubAllGlobals()
})

const button = (name: string | RegExp) => screen.getByRole('button', { name }) as HTMLButtonElement
const pdf = () => new File(['%PDF-1.4'], 'resume.pdf', { type: 'application/pdf' })
const go = async (route: string) => {
  act(() => {
    location.hash = `#/${route}`
  })
  await waitFor(() => expect(location.hash).toBe(`#/${route}`))
}

// Upload (F1-5) with mock data: PDF, then a Wanted posting id
async function fillDocuments() {
  const user = userEvent.setup()
  await user.upload(screen.getByLabelText('PDF 파일'), pdf())
  await screen.findByLabelText(/AI로 보낼 이력서 텍스트/)
  await user.type(screen.getByLabelText(/원티드 공고 링크/), '12345')
  return user
}

// Upload → setup → "준비 시작" (creates the mock session) → straight to the last preparation step
async function startInterview(mode: RegExp) {
  render(<App />)
  const user = await fillDocuments()
  await user.click(button('면접 설정으로'))
  await user.click(await screen.findByLabelText(mode))
  await user.click(button('준비 시작'))
  await screen.findByRole('heading', { name: '환경 체크' })
  await go('prepare/routine')
  await user.click(await screen.findByRole('button', { name: '면접 시작' }, { timeout: 4000 }))
  return user
}

test('every screen route renders a page heading', () => {
  for (const route of Object.keys(SCREENS)) {
    location.hash = `#/${route}`
    const { unmount } = render(<App />)
    expect(screen.getAllByRole('heading', { level: 1 }), route).toHaveLength(1)
    unmount()
  }
})

test('unknown route falls back to the upload screen', () => {
  location.hash = '#/nope'
  render(<App />)
  expect(screen.getByRole('heading', { level: 1 }).textContent).toContain('서류를 올리면')
})

test('navigating to another route changes the document title', async () => {
  location.hash = '#/login'
  render(<App />)
  expect(document.title).toBe("로그인 · I'm Ready")
  location.hash = '#/setup'
  await waitFor(() => expect(document.title).toBe("면접 설정 · I'm Ready"))
  expect(document.activeElement).toBe(screen.getByRole('heading', { level: 1 }))
})

test('screens with work left show the task and link to the error states; finished ones show none', () => {
  for (const route of Object.keys(SCREENS)) {
    location.hash = `#/${route}`
    const { unmount } = render(<App />)
    // on dialog screens the header sits behind the dim, so look past aria-hidden
    const note = screen.queryByRole('complementary', { name: '화면 구현 상태', hidden: true })
    if (SCREEN_TASKS[route]) {
      expect(note?.textContent, route).toContain(`남은 구현 · ${SCREEN_TASKS[route]}`)
      expect(note?.querySelector('a')?.getAttribute('href')).toBe('#/errors')
    } else {
      expect(note, route).toBeNull()
    }
    unmount()
  }
})

test('upload shows the redacted resume and enables next once a posting is given', async () => {
  const user = userEvent.setup()
  render(<App />)
  expect(button('면접 설정으로').disabled).toBe(true)
  await user.upload(screen.getByLabelText('PDF 파일'), pdf())
  const text = (await screen.findByLabelText(/AI로 보낼 이력서 텍스트/)) as HTMLTextAreaElement
  expect(text.value).toContain('[이메일]')
  expect(screen.getByText('resume.pdf')).toBeTruthy()
  expect(screen.getByText('개인정보 1개 지움')).toBeTruthy()
  expect(button('면접 설정으로').disabled).toBe(true)
  await user.type(screen.getByLabelText(/원티드 공고 링크/), '12345')
  expect(button('면접 설정으로').disabled).toBe(false)
  await user.clear(text)
  await user.type(text, '짧은 글')
  expect(button('면접 설정으로').disabled).toBe(true)
})

test('going back to upload keeps the entered documents', async () => {
  render(<App />)
  const user = await fillDocuments()
  await user.click(button('면접 설정으로'))
  await user.click(await screen.findByRole('link', { name: '서류 다시 올리기' }))
  expect(((await screen.findByLabelText(/AI로 보낼 이력서 텍스트/)) as HTMLTextAreaElement).value).toContain('[이메일]')
})

test('setup cannot start the preparation without documents', async () => {
  location.hash = '#/setup'
  render(<App />)
  expect(button('준비 시작').disabled).toBe(true)
})

test('the persona picked on setup goes into session creation', async () => {
  render(<App />)
  const user = await fillDocuments()
  await user.click(button('면접 설정으로'))
  await user.click(await screen.findByLabelText(/엄격한 관리자/))
  await user.click(button('준비 시작'))
  await waitFor(() => expect(getSession().session?.persona).toBe('strict'))
})

test('practice: answer, then the feedback dialog opens; next question moves on', async () => {
  const user = await startInterview(/연습용/)
  expect(await screen.findByRole('heading', { level: 1, name: /장애 원인/ })).toBeTruthy()
  await user.click(button('시작하기'))
  await user.click(await screen.findByRole('button', { name: '답변 완료' }))
  expect(await screen.findByRole('dialog', { name: '답변 피드백' })).toBeTruthy()
  expect(screen.getByText('시도 1 / 5')).toBeTruthy()
  await user.click(button('다음 질문'))
  expect(await screen.findByRole('heading', { level: 1, name: /의견이 달랐을 때/ })).toBeTruthy()
})

test('real: five answers in a row end the session on the analysis screen', async () => {
  const user = await startInterview(/실전용/)
  for (let n = 1; n <= 5; n++) {
    await screen.findByText(`질문 ${n} / 5`)
    await user.click(await screen.findByRole('button', { name: '시작하기' }))
    await user.click(await screen.findByRole('button', { name: n === 5 ? '답변 완료하고 면접 마치기' : '답변 완료하고 다음 질문' }))
  }
  expect(await screen.findByRole('heading', { level: 1, name: '면접이 끝났어요' })).toBeTruthy()
})

test('mic permission denied shows the guide and stays on the question', async () => {
  const user = await startInterview(/연습용/)
  vi.stubGlobal('navigator', { mediaDevices: { getUserMedia: vi.fn().mockRejectedValue(new Error('denied')) } })
  await user.click(await screen.findByRole('button', { name: '시작하기' }))
  expect((await screen.findByRole('alert')).textContent).toContain('자물쇠 아이콘')
  expect(button('시작하기')).toBeTruthy()
})

test('the environment check shows the permission guide when the mic is blocked', async () => {
  vi.stubGlobal('navigator', { mediaDevices: { getUserMedia: vi.fn().mockRejectedValue(new Error('denied')) } })
  location.hash = '#/prepare'
  render(<App />)
  await userEvent.click(button('테스트 시작'))
  expect((await screen.findByRole('alert')).textContent).toContain('자물쇠 아이콘')
})

test('practice and real without a session show the sample questions with recording off', () => {
  location.hash = '#/practice'
  render(<App />)
  expect(button('시작하기').disabled).toBe(true)
  expect(screen.getByRole('link', { name: '서류 업로드' }).getAttribute('href')).toBe('#/upload')
})
