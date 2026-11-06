import { afterEach, beforeEach, expect, test, vi } from 'vitest'

// A reload is a fresh import of session.ts with the tab's sessionStorage left as it was
const reload = async () => {
  vi.resetModules()
  return import('./session')
}

beforeEach(() => {
  vi.stubEnv('VITE_USE_MOCK', 'true')
  sessionStorage.clear()
})
afterEach(() => vi.unstubAllEnvs())

test('the documents, choices and session survive a reload; the removed personal values do not', async () => {
  const before = await reload()
  before.updateDraft({
    fileName: 'cv.pdf',
    redacted: { text: '경력 요약', removed: [{ type: 'email', value: 'me@example.com' }], truncated: false },
    resumeText: '경력 요약 텍스트입니다. 프로젝트를 이끌었습니다.',
    postingId: '12345',
    mode: 'real',
  })
  before.startSession()
  await vi.waitFor(() => expect(before.getSession().session).not.toBeNull())
  before.goToQuestion(2)
  expect(sessionStorage.getItem('imready.session')).not.toContain('me@example.com')

  const after = await reload()
  const s = after.getSession()
  expect(s.draft).toMatchObject({ fileName: 'cv.pdf', postingId: '12345', mode: 'real', resumeText: '경력 요약 텍스트입니다. 프로젝트를 이끌었습니다.' })
  expect(s.draft.redacted?.removed).toEqual([{ type: 'email', value: '' }])
  expect(s.session?.session_id).toBe('s_mock')
  expect(s.index).toBe(2)
  // the question audio is fetched again, so the last preparation step does not wait for good
  await vi.waitFor(() => expect(after.getSession().audioReady).toBe(true))
})

test('a request cut by the reload is not kept as running, and resetting clears what was kept', async () => {
  sessionStorage.setItem('imready.session', JSON.stringify({ draft: { postingId: '1' }, session: null, index: 0, answers: {}, ended: false }))
  const s = await reload()
  expect(s.getSession()).toMatchObject({ creating: false, error: '', session: null, draft: { postingId: '1', job: 'ai_engineer' } })
  s.resetSession()
  expect(sessionStorage.getItem('imready.session')).toBeNull()
})

test('unreadable storage starts empty', async () => {
  sessionStorage.setItem('imready.session', '{not json')
  const s = await reload()
  expect(s.getSession().draft.postingId).toBe('')
})
