import { afterEach, beforeEach, expect, test, vi } from 'vitest'
import { createSession, redactResume, submitAnswer } from './client'
import { getToken } from './token'
import type { CreateSessionInput } from './types'

const input: CreateSessionInput = {
  resumeText: '가상 이력서: 백엔드 개발자, 가상회사 2022.03-현재, 기술 Java Spring',
  job: 'ai_engineer',
  persona: 'friendly',
  mode: 'practice',
  jobPostingText: '가상 공고: AI 엔지니어',
}

const fetchMock = vi.fn()

beforeEach(() => {
  vi.stubGlobal('fetch', fetchMock)
  vi.stubEnv('VITE_API_BASE_URL', 'http://localhost:8000')
  vi.stubEnv('VITE_USE_MOCK', 'false')
})

afterEach(() => {
  fetchMock.mockReset()
  vi.unstubAllGlobals()
  vi.unstubAllEnvs()
})

test('createSession sends bearer token and form fields to /sessions', async () => {
  fetchMock.mockResolvedValue(
    new Response(JSON.stringify({ session_id: 's_1', job: 'ai_engineer', persona: 'friendly', mode: 'practice', questions: [] }), {
      status: 201,
    }),
  )
  await createSession(input)
  const [url, init] = fetchMock.mock.calls[0]
  expect(url).toBe('http://localhost:8000/sessions')
  expect(init.headers.Authorization).toBe(`Bearer ${getToken()}`)
  expect((init.body as FormData).get('job')).toBe('ai_engineer')
  expect((init.body as FormData).get('resume_text')).toBe(input.resumeText)
  expect((init.body as FormData).get('job_posting_text')).toBe('가상 공고: AI 엔지니어')
})

test('createSession throws the API error message on failure', async () => {
  fetchMock.mockResolvedValue(
    new Response(JSON.stringify({ error: { code: 'JOB_POSTING_REQUIRED', message: '공고를 입력해 주세요.' } }), { status: 400 }),
  )
  await expect(createSession(input)).rejects.toThrow('공고를 입력해 주세요.')
})

test('createSession shows a Korean message when the server is unreachable', async () => {
  fetchMock.mockRejectedValue(new TypeError('Failed to fetch'))
  await expect(createSession(input)).rejects.toThrow('서버에 연결하지 못했습니다.')
})

test('createSession shows a Korean message when the error body is not JSON', async () => {
  fetchMock.mockResolvedValue(new Response('Internal Server Error', { status: 500 }))
  await expect(createSession(input)).rejects.toThrow('요청에 실패했습니다.')
})

test('createSession returns five mock questions without fetch in mock mode', async () => {
  vi.stubEnv('VITE_USE_MOCK', 'true')
  const res = await createSession(input)
  expect(res.questions).toHaveLength(5)
  expect(fetchMock).not.toHaveBeenCalled()
})

test('submitAnswer posts question_id and audio to /sessions/{id}/answers', async () => {
  fetchMock.mockResolvedValue(new Response('{}', { status: 200 }))
  await submitAnswer('s_1', 'q_1', new Blob(['x']))
  const [url, init] = fetchMock.mock.calls[0]
  expect(url).toBe('http://localhost:8000/sessions/s_1/answers')
  expect((init.body as FormData).get('question_id')).toBe('q_1')
  expect((init.body as FormData).get('audio')).toBeInstanceOf(Blob)
})

test('submitAnswer adds the vision summary as JSON only when there is one (F10-2)', async () => {
  fetchMock.mockImplementation(async () => new Response('{}', { status: 200 }))
  const vision = { gaze: { front_ratio: 0.82, away_count: 1 }, posture: { shoulder_tilt_deg: 2.1, head_tilt_deg: 1, tilted_ratio: 0.1 }, face_ratio: 0.98, seconds: 30.2, module: 'v2' }
  await submitAnswer('s_1', 'q_1', new Blob(['x']), vision)
  await submitAnswer('s_1', 'q_1', new Blob(['x']), null)
  expect(JSON.parse((fetchMock.mock.calls[0][1].body as FormData).get('vision') as string)).toEqual(vision)
  expect((fetchMock.mock.calls[1][1].body as FormData).has('vision')).toBe(false)
})

test('submitAnswer returns the saved answer with its vision (F10-3)', async () => {
  const saved = { answer_id: 'a_1', attempt: 1, vision: { gaze: { front_ratio: 0.8, away_count: 0 } } }
  fetchMock.mockResolvedValue(new Response(JSON.stringify(saved), { status: 200 }))
  expect(await submitAnswer('s_1', 'q_1', new Blob(['x']))).toEqual(saved)
})

test('redactResume posts the PDF to /resumes/redact', async () => {
  fetchMock.mockResolvedValue(new Response(JSON.stringify({ text: '가상 이력서', removed: [], truncated: false }), { status: 200 }))
  const file = new File(['%PDF-1.4'], 'resume.pdf', { type: 'application/pdf' })
  const res = await redactResume(file)
  const [url, init] = fetchMock.mock.calls[0]
  expect(url).toBe('http://localhost:8000/resumes/redact')
  expect(init.headers.Authorization).toBe(`Bearer ${getToken()}`)
  expect((init.body as FormData).get('file')).toBeInstanceOf(File)
  expect(res.text).toBe('가상 이력서')
})

test('redactResume throws the API error message for a scanned PDF', async () => {
  fetchMock.mockResolvedValue(
    new Response(JSON.stringify({ error: { code: 'NO_TEXT_EXTRACTED', message: '이력서에서 텍스트를 추출하지 못했습니다.' } }), { status: 422 }),
  )
  await expect(redactResume(new File(['x'], 'a.pdf'))).rejects.toThrow('이력서에서 텍스트를 추출하지 못했습니다.')
})
