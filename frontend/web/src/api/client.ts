import { mockCreateSession, mockQuestionReport, mockRedactResume, mockSubmitAnswer } from './mock'
import { getToken } from './token'
import type { VisionSummary } from '../vision/features'
import type { AnswerResult, CreateSessionInput, EndReason, QuestionReport, ResumeRedacted, SessionCreated } from './types'

const isMock = () => import.meta.env.VITE_USE_MOCK === 'true'

// Carries the status so a screen can tell "try again" (5xx) from "this request will never pass" (4xx)
export class HttpError extends Error {
  status: number
  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

async function call(path: string, init: RequestInit = {}): Promise<Response> {
  let res: Response
  try {
    res = await fetch(`${import.meta.env.VITE_API_BASE_URL}${path}`, {
      ...init,
      headers: { Authorization: `Bearer ${getToken()}` },
    })
  } catch {
    throw new Error('서버에 연결하지 못했습니다.')
  }
  if (!res.ok) {
    const data = await res.json().catch(() => null)
    throw new HttpError(res.status, data?.error?.message ?? '요청에 실패했습니다.')
  }
  return res
}

export async function createSession(input: CreateSessionInput): Promise<SessionCreated> {
  if (isMock()) return mockCreateSession(input)

  const body = new FormData()
  body.append('resume_text', input.resumeText)
  body.append('job', input.job)
  body.append('persona', input.persona)
  body.append('mode', input.mode)
  if (input.jobPostingId) body.append('job_posting_id', input.jobPostingId)
  if (input.jobPostingText) body.append('job_posting_text', input.jobPostingText)

  return (await call('/sessions', { method: 'POST', body })).json()
}

// API.md 7-1: PDF -> text with personal details replaced, for the user to confirm before any AI call
export async function redactResume(file: File): Promise<ResumeRedacted> {
  if (isMock()) return mockRedactResume()
  const body = new FormData()
  body.append('file', file)
  return (await call('/resumes/redact', { method: 'POST', body })).json()
}

// Returns an object URL for the question audio (API.md section 2). Caller revokes it.
export async function fetchQuestionAudio(sessionId: string, questionId: string): Promise<string> {
  if (isMock()) return ''
  const res = await call(`/sessions/${sessionId}/questions/${questionId}/audio`)
  return URL.createObjectURL(await res.blob())
}

// `vision` is the webcam summary (API.md 3번 "vision 형식", F10-2); left out when the camera was off or refused.
// The mock answers with that same vision so the feedback screens show it without a backend.
export async function submitAnswer(sessionId: string, questionId: string, audio: Blob, vision: VisionSummary | null = null): Promise<AnswerResult> {
  if (isMock()) return mockSubmitAnswer(questionId, vision)
  const body = new FormData()
  body.append('question_id', questionId)
  body.append('audio', audio, 'answer.webm')
  if (vision) body.append('vision', JSON.stringify(vision))
  return (await call(`/sessions/${sessionId}/answers`, { method: 'POST', body })).json()
}

export async function fetchQuestionReport(sessionId: string, questionId: string): Promise<QuestionReport> {
  if (isMock()) return mockQuestionReport(questionId)
  return (await call(`/sessions/${sessionId}/questions/${questionId}/report`)).json()
}

export async function endSession(sessionId: string, reason: EndReason): Promise<void> {
  if (isMock()) return
  const body = new FormData()
  body.append('end_reason', reason)
  await call(`/sessions/${sessionId}/end`, { method: 'POST', body })
}
