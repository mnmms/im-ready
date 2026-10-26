import { afterEach, expect, test, vi } from 'vitest'

afterEach(() => {
  vi.restoreAllMocks()
  vi.resetModules()
})

test('getToken creates once and reuses the stored value', async () => {
  localStorage.clear()
  const { getToken } = await import('./token')
  const first = getToken()
  expect(first).not.toBe('')
  expect(getToken()).toBe(first)
  expect(localStorage.getItem('imready.token')).toBe(first)
})

test('getToken works when localStorage throws', async () => {
  vi.spyOn(Storage.prototype, 'getItem').mockImplementation(() => {
    throw new Error('blocked')
  })
  vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => {
    throw new Error('blocked')
  })
  const { getToken } = await import('./token')
  const first = getToken()
  expect(first).not.toBe('')
  expect(getToken()).toBe(first)
})
