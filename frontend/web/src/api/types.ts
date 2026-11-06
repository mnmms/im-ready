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

// docs/API.md section 3-1 (POST /sessions/{id}/end) [proposed: 10.27]
export type EndReason = 'user_stop' | 'time_limit' | 'silence'

export type Star = { s: boolean; t: boolean; a: boolean; r: boolean }

// docs/API.md section 3 (POST /sessions/{id}/answers)
export interface Metrics {
  speech_rate_wpm: number | null
  pauses: { count: number; total_sec: number; max_sec: number }
  filler_words: { count: number; items: Record<string, number> }
  volume: { segments_db: number[]; std_db: number; trend_db: number } | null
  tone: { f0_median_hz: number; f0_std_semitone: number; flag: 'high' | null } | null
  tremor: { jitter_pct: number; shimmer_pct: number; flag: 'high' | null } | null
}

export interface PreviousAttempt {
  attempt: number
  score: number
  star: Star
  speech_rate_wpm: number | null
  filler_count: number
  summary: string
}

export interface Feedback {
  strengths: string[]
  improvements: string[]
  guide: string
  previous_attempt: PreviousAttempt | null
}

export interface AnswerResult {
  answer_id: string
  attempt: number
  rubric_version: string
  attempted_at: string
  transcript: { text: string }
  metrics: Metrics
  evaluation: {
    star: Star
    competency: { competency_id: string; score: number; evidence: string[]; comment: string }
  }
  vision: VisionSummary | null // the webcam summary as sent; null without a camera (F10-3)
  feedback: Feedback | null // practice mode only
}

// docs/API.md section 4-1 (GET /sessions/{id}/questions/{qid}/report) [proposed: 10.30]
export interface QuestionReport {
  question_id: string
  attempts_count: number
  trend: {
    attempt: number
    attempted_at: string
    score: number
    star: Star
    speech_rate_wpm: number | null
    filler_count: number
    pause_total_sec: number
  }[]
  weaknesses: { resolved: string[]; remaining: string[] }
  summary: string
  practice: { point: string; keep: string; add: string }[]
  last_feedback: Feedback | null
}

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
