import { act, cleanup, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, expect, test, vi } from 'vitest'
import { mockCreateSession } from './api/mock'
import type { CreateSessionInput } from './api/types'
import Ready from './Ready'

// Drive the mic level by hand instead of Web Audio
let onLevel: (rms: number, voice: boolean) => void = () => {}
vi.mock('./silence', () => ({
  watchLevel: (_stream: MediaStream, cb: typeof onLevel) => {
    onLevel = cb
    return () => {}
  },
}))

const input: CreateSessionInput = { resumeText: '가상 이력서', job: 'ai_engineer', persona: 'friendly', mode: 'practice' }
let now = 0

beforeEach(() => {
  vi.stubGlobal('navigator', { mediaDevices: { getUserMedia: vi.fn().mockResolvedValue({ getTracks: () => [] }) } })
  vi.spyOn(Date, 'now').mockImplementation(() => now)
})
afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
})

async function readSentence(rms: number) {
  render(<Ready input={input} session={mockCreateSession(input)} error="" onRetry={() => {}} onBack={() => {}} onStart={() => {}} />)
  await userEvent.click(screen.getByRole('button', { name: '마이크 테스트' }))
  await screen.findByText(/문장을 끝까지 읽어 주세요/)
  // 3 s of voice, then 1.5 s of silence ends the test
  act(() => {
    for (now = 0; now <= 3000; now += 200) onLevel(rms, rms > 0.01)
    expect(screen.queryByText(/문장을 끝까지 읽어 주세요/)).toBeTruthy()
    for (; now <= 4600; now += 200) onLevel(0.002, false)
  })
}

test('mic test waits for the end of the sentence and reports a good level', async () => {
  await readSentence(0.03)
  expect(screen.getByText(/목소리가 잘 들려요/)).toBeTruthy()
})

test('mic test reports a quiet voice', async () => {
  await readSentence(0.012)
  expect(screen.getByText(/목소리가 조금 작아요/)).toBeTruthy()
})
