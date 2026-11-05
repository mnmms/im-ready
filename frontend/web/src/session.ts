import { useState, useSyncExternalStore } from 'react'
import { createSession, endSession, fetchQuestionAudio, HttpError } from './api/client'
import type { AnswerResult, CreateSessionInput, EndReason, Job, Mode, Persona, ResumeRedacted, SessionCreated } from './api/types'
import { to } from './router'
import { closeCamera, resetCamera } from './vision/camera'
import { resetVision } from './vision/observer'

// State shared by the hash-routed screens: the documents and choices entered on upload/setup,
// the session POST /sessions returns, and where the user is in the questions. [proposed: 11.04] Also kept in this tab's
// sessionStorage, so a reload or a slip to another page does not make the user upload and generate again; it goes when
// the tab closes. The personal values the redaction removed are not kept, only their types.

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
  audioReady: boolean // every question audio is fetched (or failed), so the questions start without buffering
  index: number // current question
  answers: Record<string, AnswerResult[]> // uploaded answers per question id, oldest first
  ended: boolean // POST /sessions/{id}/end succeeded, so answers are refused (409 SESSION_ENDED)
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
  audioReady: false,
  index: 0,
  answers: {},
  ended: false,
}

const STORE = 'imready.session'

// creating/error/audioReady are not kept: a request cut by the reload is gone, and the audio is fetched again
function save() {
  const { draft, session, index, answers, ended } = state
  const redacted = draft.redacted && { ...draft.redacted, removed: draft.redacted.removed.map((x) => ({ type: x.type, value: '' })) }
  try {
    sessionStorage.setItem(STORE, JSON.stringify({ draft: { ...draft, redacted }, session, index, answers, ended }))
  } catch {
    // storage blocked or full: the interview still runs from memory
  }
}

function load(): State {
  try {
    const kept = JSON.parse(sessionStorage.getItem(STORE) ?? 'null')
    if (kept?.draft) return { ...INITIAL, ...kept, draft: { ...INITIAL.draft, ...kept.draft } }
  } catch {
    // unreadable: start empty
  }
  return INITIAL
}

let state = load()
let request = 0
const listeners = new Set<() => void>()

function set(patch: Partial<State>) {
  state = { ...state, ...patch }
  save()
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

// Question audio fetched ahead on the routine screen; object URLs live until the next session starts
const audio = new Map<string, Promise<string>>()

export function questionAudio(sessionId: string, questionId: string) {
  let p = audio.get(questionId)
  if (!p) {
    p = fetchQuestionAudio(sessionId, questionId)
    p.catch(() => audio.delete(questionId)) // a failed fetch is tried again when the question opens
    audio.set(questionId, p)
  }
  return p
}

function clearAudio() {
  audio.forEach((p) => p.then((u) => u && URL.revokeObjectURL(u), () => {}))
  audio.clear()
}

// Starts POST /sessions when the preparation steps begin, so its 10-20 s run behind them (F1-5)
export function startSession() {
  const id = ++request
  clearAudio()
  set({ session: null, creating: true, error: '', audioReady: false, index: 0, answers: {}, ended: false })
  createSession(toInput(state.draft)).then(
    (s) => {
      if (id !== request) return
      set({ session: s, creating: false })
      prefetchAudio(s, id)
    },
    (e) => id === request && set({ creating: false, error: errorMessage(e) }),
  )
}

function prefetchAudio(s: SessionCreated, id: number) {
  Promise.allSettled(s.questions.map((q) => questionAudio(s.session_id, q.id))).then(() => id === request && set({ audioReady: true }))
}
// a session kept from before a reload has no audio in memory yet
if (state.session) prefetchAudio(state.session, request)

// Practice after an interview: the finished session takes no more answers (409 SESSION_ENDED), so a new practice session
// is made from the same documents. shortcut: new questions, not the same one, until the question reuse rule (source_session_id) is decided
export function restartPractice() {
  updateDraft({ mode: 'practice' })
  startSession()
}

export function goToQuestion(index: number) {
  set({ index })
}

export function addAnswer(questionId: string, answer: AnswerResult) {
  set({ answers: { ...state.answers, [questionId]: [...(state.answers[questionId] ?? []), answer] } })
}

// The interview is over, so the camera light goes off too; the next interview screen opens it again. If ending fails
// the screen stays and is retried, so the camera stays on (closed, its slot would say "turning on" for good).
export async function finishSession(reason: EndReason = 'user_stop') {
  if (state.session && !state.ended) {
    try {
      await endSession(state.session.session_id, reason)
    } catch (e) {
      // A lost response can leave the session already ended, so the retry gets 409 SESSION_ENDED
      if (!(e instanceof HttpError && e.status === 409)) throw e
    }
    set({ ended: true })
  }
  closeCamera()
}

// Ends the session before the practice summary
export function useEndPractice() {
  const [error, setError] = useState('')
  async function end() {
    setError('')
    try {
      await finishSession('user_stop')
      location.hash = to('practice/done')
    } catch (e) {
      setError(errorMessage(e))
    }
  }
  return { end, error }
}

// Tests start from an empty state
export function resetSession() {
  request++
  clearAudio()
  resetCamera()
  resetVision()
  state = INITIAL
  try {
    sessionStorage.removeItem(STORE)
  } catch {
    // nothing kept
  }
  listeners.forEach((l) => l())
}
