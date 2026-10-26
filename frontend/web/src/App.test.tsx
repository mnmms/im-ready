import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, expect, test, vi } from 'vitest'
import App from './App'

beforeEach(() => vi.stubEnv('VITE_USE_MOCK', 'true'))
afterEach(() => vi.unstubAllEnvs())

test('clicking start shows five questions', async () => {
  render(<App />)
  await userEvent.click(screen.getByRole('button', { name: '세션 시작' }))
  const list = await screen.findByRole('list', { name: '질문 목록' })
  expect(list.querySelectorAll('li')).toHaveLength(5)
})
