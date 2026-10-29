import { useSyncExternalStore } from 'react'
import { createSession, endSession } from './api/client'
import type { CreateSessionInput, EndReason, Job, Mode, Persona, ResumeRedacted, SessionCreated } from './api/types'

// State shared by the hash-routed screens: the documents and choices entered on upload/setup,
// the session POST /sessions returns, and where the user is in the questions. Kept in memory only
// (nothing about the resume is stored in the browser).

export type PostingSource = 'wanted' | 'text'

export interface Draft {
  job: Job
  fileName: string
  redacted: ResumeRedacted | null
  resumeText: string // the redacted text after the user checked and edited it
  postingSource: PostingSource
  postingId: string
  postingText: string
  mode: Mode
  persona: Persona
}

interface State {
  draft: Draft
  session: SessionCreated | null
  creating: boolean
  error: string
  index: number // current question
  attempts: Record<string, number> // uploaded answers per question id
}

// Same limit as POST /sessions (API.md section 1)
export const MIN_RESUME_CHARS = 20
// PRD 3: practice allows 5 attempts per question
export const MAX_ATTEMPTS = 5

const INITIAL: State = {
  draft: {
    job: 'ai_engineer',
    fileName: '',
    redacted: null,
    resumeText: '',
    postingSource: 'wanted',
    postingId: '',
    postingText: '',
    mode: 'practice',
    persona: 'friendly',
  },
  session: null,
  creating: false,
  error: '',
  index: 0,
  attempts: {},
}

let state = INITIAL
let request = 0
const listeners = new Set<() => void>()

function set(patch: Partial<State>) {
  state = { ...state, ...patch }
  listeners.forEach((l) => l())
}

const subscribe = (l: () => void) => {
  listeners.add(l)
  return () => listeners.delete(l)
}

export const useSession = () => useSyncExternalStore(subscribe, () => state)
export const getSession = () => state

export const errorMessage = (e: unknown) => (e instanceof Error ? e.message : '요청에 실패했습니다.')

export function updateDraft(patch: Partial<Draft>) {
  set({ draft: { ...state.draft, ...patch } })
}

export function postingValue(d: Draft) {
  return d.postingSource === 'wanted' ? d.postingId.trim() : d.postingText.trim()
}

export const draftReady = (d: Draft) => d.resumeText.trim().length >= MIN_RESUME_CHARS && postingValue(d) !== ''

function toInput(d: Draft): CreateSessionInput {
  return {
    resumeText: d.resumeText,
    job: d.job,
    persona: d.persona,
    mode: d.mode,
    jobPostingId: d.postingSource === 'wanted' ? d.postingId.trim() : undefined,
    jobPostingText: d.postingSource === 'text' ? d.postingText.trim() : undefined,
  }
}

// Starts POST /sessions when the preparation steps begin, so its 10-20 s run behind them (F1-5)
export function startSession() {
  const id = ++request
  set({ session: null, creating: true, error: '', index: 0, attempts: {} })
  createSession(toInput(state.draft)).then(
    (s) => id === request && set({ session: s, creating: false }),
    (e) => id === request && set({ creating: false, error: errorMessage(e) }),
  )
}

export function goToQuestion(index: number) {
  set({ index })
}

export function countAttempt(questionId: string) {
  set({ attempts: { ...state.attempts, [questionId]: (state.attempts[questionId] ?? 0) + 1 } })
}

export async function finishSession(reason: EndReason = 'user_stop') {
  if (state.session) await endSession(state.session.session_id, reason)
}

// Tests start from an empty state
export function resetSession() {
  request++
  state = INITIAL
  listeners.forEach((l) => l())
}
