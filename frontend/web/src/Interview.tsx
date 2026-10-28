import { useEffect, useRef, useState } from 'react'
import { endSession, fetchQuestionAudio, submitAnswer } from './api/client'
import type { SessionCreated } from './api/types'
import { watchVoice } from './silence'

const MAX_ANSWER_MS = 120_000 // PRD 3: answer time limit is 2 minutes
const SILENCE_MS = 10_000 // PRD 3: stop after 10 seconds without speech

type Phase = 'idle' | 'recording' | 'uploading' | 'uploaded' | 'failed'

const errorMessage = (e: unknown) => (e instanceof Error ? e.message : '요청에 실패했습니다.')

export default function Interview({ session }: { session: SessionCreated }) {
  const [index, setIndex] = useState(0)
  const [phase, setPhase] = useState<Phase>('idle')
  const [audioUrl, setAudioUrl] = useState('')
  const [audioFailed, setAudioFailed] = useState(false)
  const [error, setError] = useState('')
  const [finished, setFinished] = useState(false)
  const recorder = useRef<MediaRecorder | null>(null)
  const timer = useRef(0)
  const recorded = useRef<Blob | null>(null)
  const stopWatch = useRef<() => void>(() => {})

  const question = session.questions[index]
  const isLast = index === session.questions.length - 1

  useEffect(() => {
    let cancelled = false
    let url = ''
    fetchQuestionAudio(session.session_id, question.id)
      .then((u) => {
        url = u
        if (!cancelled) setAudioUrl(u)
      })
      .catch(() => !cancelled && setAudioFailed(true))
      .finally(() => cancelled && url && URL.revokeObjectURL(url))
    return () => {
      cancelled = true
      if (url) URL.revokeObjectURL(url)
    }
  }, [session.session_id, question.id])

  // Release the mic if the screen closes mid-recording
  useEffect(
    () => () => {
      window.clearTimeout(timer.current)
      stopWatch.current()
      if (recorder.current?.state === 'recording') recorder.current.stop()
    },
    [],
  )

  async function upload() {
    setPhase('uploading')
    setError('')
    try {
      await submitAnswer(session.session_id, question.id, recorded.current!)
      setPhase('uploaded')
    } catch (e) {
      setError(errorMessage(e))
      setPhase('failed')
    }
  }

  async function startRecording() {
    setError('')
    let stream: MediaStream
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: true })
    } catch {
      setError('마이크를 사용할 수 없습니다. 브라우저의 마이크 권한을 확인해 주세요.')
      return
    }
    const chunks: Blob[] = []
    const rec = new MediaRecorder(stream)
    rec.ondataavailable = (e) => chunks.push(e.data)
    let neverSpoke = false
    rec.onstop = () => {
      stream.getTracks().forEach((t) => t.stop())
      window.clearTimeout(timer.current)
      stopWatch.current()
      if (neverSpoke) {
        // PRD 8: a silent recording is not sent, the user records again
        setError('목소리가 들리지 않았습니다. 마이크를 확인하고 다시 녹음해 주세요.')
        setPhase('idle')
        return
      }
      recorded.current = new Blob(chunks, { type: rec.mimeType })
      void upload()
    }
    rec.start()
    recorder.current = rec
    timer.current = window.setTimeout(() => rec.stop(), MAX_ANSWER_MS)
    stopWatch.current = watchVoice(stream, SILENCE_MS, (heardVoice) => {
      neverSpoke = !heardVoice
      rec.stop()
    })
    setPhase('recording')
  }

  async function next() {
    setError('')
    if (!isLast) {
      setIndex(index + 1)
      setPhase('idle')
      setAudioUrl('')
      setAudioFailed(false)
      return
    }
    try {
      await endSession(session.session_id, 'user_stop')
      setFinished(true)
    } catch (e) {
      setError(errorMessage(e))
    }
  }

  if (finished) return <p>면접이 끝났습니다. 수고하셨습니다.</p>

  return (
    <section aria-label="문답">
      <p className="progress">
        {index + 1} / {session.questions.length}
      </p>
      <h2 className="question">{question.text}</h2>
      {audioUrl && <audio src={audioUrl} controls autoPlay aria-label="질문 음성" />}
      {audioFailed && <p>질문 음성을 불러오지 못했습니다. 질문 글을 보고 답해 주세요.</p>}

      <div className="actions">
        {phase === 'idle' && (
          <button type="button" className="btn-primary" onClick={startRecording}>
            답변 시작
          </button>
        )}
        {phase === 'recording' && (
          <button type="button" className="btn-primary" onClick={() => recorder.current?.stop()}>
            답변 끝내기
          </button>
        )}
        {phase === 'uploading' && <p role="status">답변을 올리는 중입니다.</p>}
        {phase === 'failed' && (
          <>
            <button type="button" className="btn-primary" onClick={upload}>
              다시 올리기
            </button>
            <button type="button" className="btn-primary" onClick={startRecording}>
              다시 녹음
            </button>
          </>
        )}
        {phase === 'uploaded' && (
          <button type="button" className="btn-primary" onClick={next}>
            {isLast ? '면접 종료' : '다음 질문'}
          </button>
        )}
      </div>
      {phase === 'recording' && <p role="status">녹음 중입니다. 최대 2분까지 녹음됩니다.</p>}
      {error && (
        <p role="alert" className="error">
          {error}
        </p>
      )}
    </section>
  )
}
