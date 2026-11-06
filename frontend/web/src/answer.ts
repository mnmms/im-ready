import { useEffect, useRef, useState } from 'react'
import { HttpError, submitAnswer } from './api/client'
import type { AnswerResult } from './api/types'
import { errorMessage, questionAudio } from './session'
import { watchVoice } from './silence'
import type { VisionSummary } from './vision/features'
import { beginAnswer, cancelAnswer, endAnswer } from './vision/observer'

// Recording one answer (F2-3): question audio, mic recording with the 2 min limit and the 10 s silence stop, upload.
// While it records, the webcam gaze/posture summary is gathered for the same upload (F10-2; none without a camera).
// Used by the practice and the real screens; each decides what happens after the upload.

export const MAX_ANSWER_MS = 120_000 // PRD 3: answer time limit is 2 minutes
const SILENCE_MS = 10_000 // PRD 3: stop after 10 seconds without speech

export type Phase = 'idle' | 'recording' | 'uploading' | 'uploaded' | 'failed'

// sessionId is null on a screen opened without going through the preparation steps (static preview)
export function useAnswer(sessionId: string | null, questionId: string, onUploaded: (result: AnswerResult) => void) {
  const [phase, setPhase] = useState<Phase>('idle')
  const [canRetryUpload, setCanRetryUpload] = useState(true)
  const [audioUrl, setAudioUrl] = useState('')
  const [audioFailed, setAudioFailed] = useState(false)
  const [error, setError] = useState('')
  const [leftMs, setLeftMs] = useState(MAX_ANSWER_MS)
  const recorder = useRef<MediaRecorder | null>(null)
  const timer = useRef(0)
  const tick = useRef(0)
  const recorded = useRef<Blob | null>(null)
  const recordedVision = useRef<VisionSummary | null>(null)
  const stopWatch = useRef<() => void>(() => {})
  const discard = useRef(false)
  const uploaded = useRef(onUploaded)
  useEffect(() => {
    uploaded.current = onUploaded
  })

  // A new question starts from the beginning (state adjusted during render, not in an effect)
  const [shownQuestion, setShownQuestion] = useState(questionId)
  if (shownQuestion !== questionId) {
    setShownQuestion(questionId)
    setPhase('idle')
    setError('')
    setLeftMs(MAX_ANSWER_MS)
    setAudioUrl('')
    setAudioFailed(false)
  }

  useEffect(() => {
    if (!sessionId) return
    let cancelled = false
    questionAudio(sessionId, questionId).then(
      (u) => !cancelled && setAudioUrl(u),
      () => !cancelled && setAudioFailed(true),
    )
    return () => {
      cancelled = true
    }
  }, [sessionId, questionId])

  // Release the mic if the screen closes mid-recording
  useEffect(
    () => () => {
      window.clearTimeout(timer.current)
      window.clearInterval(tick.current)
      stopWatch.current()
      discard.current = true
      cancelAnswer()
      if (recorder.current?.state === 'recording') recorder.current.stop()
    },
    [],
  )

  async function upload() {
    if (!sessionId || !recorded.current) return
    setPhase('uploading')
    setError('')
    try {
      const result = await submitAnswer(sessionId, questionId, recorded.current, recordedVision.current)
      setPhase('uploaded')
      uploaded.current(result)
    } catch (e) {
      setError(errorMessage(e))
      // A 4xx (e.g. 422 EMPTY_SPEECH) fails the same way for the same recording, so only recording again helps
      setCanRetryUpload(!(e instanceof HttpError && e.status < 500))
      setPhase('failed')
    }
  }

  async function start() {
    setError('')
    let stream: MediaStream
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: true })
    } catch {
      setError('마이크를 사용할 수 없어요. 브라우저 주소창 왼쪽 자물쇠 아이콘 → 마이크 → 허용을 누른 뒤 새로고침해 주세요.')
      return
    }
    const chunks: Blob[] = []
    const rec = new MediaRecorder(stream)
    rec.ondataavailable = (e) => chunks.push(e.data)
    let neverSpoke = false
    discard.current = false
    rec.onstop = () => {
      stream.getTracks().forEach((t) => t.stop())
      window.clearTimeout(timer.current)
      window.clearInterval(tick.current)
      stopWatch.current()
      if (discard.current) return cancelAnswer()
      if (neverSpoke) {
        // PRD 8: a silent recording is not sent, the user records again
        cancelAnswer()
        setError('목소리가 들리지 않았어요. 마이크를 확인하고 다시 답변해 주세요.')
        setPhase('idle')
        return
      }
      recorded.current = new Blob(chunks, { type: rec.mimeType })
      recordedVision.current = endAnswer()
      void upload()
    }
    rec.start()
    beginAnswer()
    recorder.current = rec
    const startedAt = Date.now()
    setLeftMs(MAX_ANSWER_MS)
    tick.current = window.setInterval(() => setLeftMs(Math.max(0, MAX_ANSWER_MS - (Date.now() - startedAt))), 1000)
    timer.current = window.setTimeout(() => rec.stop(), MAX_ANSWER_MS)
    stopWatch.current = watchVoice(stream, SILENCE_MS, (heardVoice) => {
      neverSpoke = !heardVoice
      rec.stop()
    })
    setPhase('recording')
  }

  const stop = () => recorder.current?.stop()

  // Throws the current recording away and returns to the start button
  function restart() {
    discard.current = true
    recorder.current?.stop()
    setLeftMs(MAX_ANSWER_MS)
    setPhase('idle')
  }

  return { phase, audioUrl, audioFailed, error, leftMs, start, stop, restart, retryUpload: upload, canRetryUpload }
}

export const formatLeft = (ms: number) => {
  const s = Math.ceil(ms / 1000)
  return `${String(Math.floor(s / 60)).padStart(2, '0')}:${String(s % 60).padStart(2, '0')}`
}
