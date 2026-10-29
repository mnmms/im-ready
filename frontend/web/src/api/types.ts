import type { VisionSummary } from '../vision/features'

// Mirrors docs/API.md section 1 (POST /sessions)
export type Job = 'ai_engineer' | 'data_scientist'
export type Persona = 'friendly' | 'strict'
export type Mode = 'practice' | 'real'

export interface Question {
  id: string
  competency_id: string
  text: string
}

export interface SessionCreated {
  session_id: string
  job: Job
  persona: Persona
  mode: Mode
  questions: Question[]
}

// docs/API.md section 3 (POST /sessions/{id}/answers) response. Only `vision` is typed here (F10-3); the evaluation,
// metrics and feedback shapes are typed when their screens use them (F4-2, F5-2)
export interface AnswerSaved {
  answer_id: string
  attempt: number
  rubric_version: string
  attempted_at: string
  transcript: Record<string, unknown> | null
  metrics: Record<string, unknown> | null
  evaluation: Record<string, unknown> | null
  vision: VisionSummary | null
  feedback: Record<string, unknown> | null
}

// docs/API.md section 3-1 (POST /sessions/{id}/end) [proposed: 10.27]
export type EndReason = 'user_stop' | 'time_limit' | 'silence'

export interface CreateSessionInput {
  resumeText: string // the text the user confirmed after POST /resumes/redact
  job: Job
  persona: Persona
  mode: Mode
  jobPostingId?: string
  jobPostingText?: string
}

// docs/API.md section 7-1 (POST /resumes/redact)
export interface ResumeRedacted {
  text: string
  removed: { type: string; value: string }[]
  truncated: boolean
}
