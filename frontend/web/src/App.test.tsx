import { cleanup, render, screen, waitFor } from '@testing-library/react'
import { afterEach, expect, test, vi } from 'vitest'
import App from './App'
import { SCREENS } from './screens'

afterEach(() => {
  cleanup()
  location.hash = ''
})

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
  window.scrollTo = vi.fn()
  location.hash = '#/login'
  render(<App />)
  expect(document.title).toBe("로그인 · I'm Ready")
  location.hash = '#/setup'
  await waitFor(() => expect(document.title).toBe("면접 설정 · I'm Ready"))
  expect(document.activeElement).toBe(screen.getByRole('heading', { level: 1 }))
})
