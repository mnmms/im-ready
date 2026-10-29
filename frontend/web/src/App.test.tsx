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

test('start shows the first question', async () => {
  render(<App />)
  await userEvent.click(screen.getByRole('button', { name: '세션 시작' }))
  expect(await screen.findByText('1 / 5')).toBeTruthy()
})

test('record, upload and next question through to the end', async () => {
  render(<App />)
  await userEvent.click(screen.getByRole('button', { name: '세션 시작' }))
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
  await userEvent.click(screen.getByRole('button', { name: '세션 시작' }))
  await userEvent.click(await screen.findByRole('button', { name: '답변 시작' }))
  expect((await screen.findByRole('alert')).textContent).toContain('마이크')
})
