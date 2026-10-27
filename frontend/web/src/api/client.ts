import { mockCreateSession } from './mock'
import { getToken } from './token'
import type { CreateSessionInput, SessionCreated } from './types'

export async function createSession(input: CreateSessionInput): Promise<SessionCreated> {
  if (import.meta.env.VITE_USE_MOCK === 'true') return mockCreateSession(input)

  const body = new FormData()
  body.append('resume_text', input.resumeText)
  body.append('job', input.job)
  body.append('persona', input.persona)
  body.append('mode', input.mode)
  if (input.jobPostingId) body.append('job_posting_id', input.jobPostingId)
  if (input.jobPostingText) body.append('job_posting_text', input.jobPostingText)

  let res: Response
  try {
    res = await fetch(`${import.meta.env.VITE_API_BASE_URL}/sessions`, {
      method: 'POST',
      headers: { Authorization: `Bearer ${getToken()}` },
      body,
    })
  } catch {
    throw new Error('서버에 연결하지 못했습니다.')
  }
  const data = await res.json().catch(() => null)
  if (!res.ok) throw new Error(data?.error?.message ?? '요청에 실패했습니다.')
  return data
}
