import { act, cleanup, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, expect, test, vi } from 'vitest'
import Practice from './Practice'
import PracticeFeedback from './PracticeFeedback'
import Prepare from './Prepare'
import Routine from './Routine'
import Setup from './Setup'
import SpeakTest from './SpeakTest'

afterEach(() => {
  cleanup()
  sessionStorage.clear()
  vi.useRealTimers()
})

test('starting an answer swaps the start button for the finish link and shows the timer', async () => {
  render(<Practice />)
  expect(screen.queryByRole('timer')).toBeNull()
  await userEvent.click(screen.getByRole('button', { name: '시작하기' }))
  expect(screen.getByRole('link', { name: '답변 완료' }).getAttribute('href')).toBe('#/practice/feedback')
  expect(screen.getByRole('timer')).toBeTruthy()
  await userEvent.click(screen.getByRole('button', { name: '처음부터 다시 답변' }))
  expect(screen.getByRole('button', { name: '시작하기' })).toBeTruthy()
})

test('practice feedback is a modal dialog whose close link stays on the same question', () => {
  render(<PracticeFeedback />)
  const dialog = screen.getByRole('dialog', { name: '답변 피드백' })
  expect(dialog.getAttribute('aria-modal')).toBe('true')
  expect(screen.getByRole('link', { name: '피드백을 닫고 같은 질문 화면에 머무르기' }).getAttribute('href')).toBe('#/practice')
  // the practice screen behind the dim is hidden from assistive tech
  expect(screen.queryByRole('button', { name: '시작하기' })).toBeNull()
})

test('the answer guide opens and closes', async () => {
  render(<Practice />)
  const toggle = screen.getByRole('button', { name: '보기' })
  await userEvent.click(toggle)
  expect(toggle.getAttribute('aria-expanded')).toBe('true')
  expect(screen.getByRole('note')).toBeTruthy()
})

test('mic check toggles its pressed state', async () => {
  render(<Prepare />)
  const mic = screen.getByRole('button', { name: '테스트 시작' })
  await userEvent.click(mic)
  expect(mic.getAttribute('aria-pressed')).toBe('true')
  expect(mic.textContent).toBe('중지')
})

test('sentence check is a dialog with its title as the page heading', () => {
  render(<SpeakTest />)
  expect(screen.getByRole('dialog', { name: '아래 문장을 5초 안에 읽어주세요.' })).toBeTruthy()
  expect(screen.getByRole('heading', { level: 1 }).textContent).toBe('아래 문장을 5초 안에 읽어주세요.')
})

test('preparation steps finish one after another', () => {
  vi.useFakeTimers()
  render(<Routine />)
  expect(screen.getAllByText('진행 중', { exact: false })).toHaveLength(1)
  // each step schedules the next one after it renders
  for (let i = 0; i < 3; i++) act(() => vi.advanceTimersByTime(1500))
  expect(screen.getAllByText('완료', { exact: false })).toHaveLength(3)
})

test('the mode chosen on setup decides where the interview starts', async () => {
  render(<Setup />)
  await userEvent.click(screen.getByRole('radio', { name: /실전용/ }))
  cleanup()
  render(<Routine />)
  expect(screen.getByRole('link', { name: '면접 시작' }).getAttribute('href')).toBe('#/real')
})
