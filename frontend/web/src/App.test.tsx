import { render, screen } from '@testing-library/react'
import { afterEach, expect, test } from 'vitest'
import App from './App'
import { SCREENS } from './screens'

afterEach(() => {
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
