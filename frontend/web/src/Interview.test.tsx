import { act, cleanup, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, expect, test, vi } from 'vitest'
import { mockCreateSession } from './api/mock'
import Interview from './Interview'

const watch = vi.hoisted(() => ({ onSilence: (_heard: boolean) => {} }))
vi.mock('./silence', () => ({
  watchVoice: (_stream: unknown, _ms: number, onSilence: (heard: boolean) => void) => {
    watch.onSilence = onSilence
    return () => {}
  },
}))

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

async function startRecording() {
  const session = mockCreateSession({ resumeText: '가상 이력서', job: 'ai_engineer', persona: 'friendly', mode: 'practice' })
  render(<Interview session={session} />)
  await userEvent.click(await screen.findByRole('button', { name: '답변 시작' }))
  await screen.findByRole('button', { name: '답변 끝내기' })
}

test('10s of silence after speaking ends the answer and uploads it', async () => {
  await startRecording()
  act(() => watch.onSilence(true))
  expect(await screen.findByRole('button', { name: '다음 질문' })).toBeTruthy()
})

test('10s of silence without any voice does not upload and asks to record again', async () => {
  await startRecording()
  act(() => watch.onSilence(false))
  expect((await screen.findByRole('alert')).textContent).toContain('목소리가 들리지 않았습니다')
  expect(screen.getByRole('button', { name: '답변 시작' })).toBeTruthy()
  expect(screen.queryByRole('button', { name: '다음 질문' })).toBeNull()
})
