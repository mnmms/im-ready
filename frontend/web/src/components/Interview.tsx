import { useRef, type ReactNode } from 'react'
import { formatLeft, MAX_ANSWER_MS } from '../answer'
import type { ShownQuestion } from '../questions'
import { Chip, Placeholder } from './Layout'

// Interviewer video with my face in the corner; `task` is the board task that wires the camera
export function Stage({ task }: { task: string }) {
  return (
    <section className="vstage fill" aria-label="면접 화면">
      <div className="placeholder dark video" role="img" aria-label="면접관 영상 자리">
        면접관 영상
      </div>
      <Placeholder dark label="내 얼굴 미리보기" task={task} className="pip" />
    </section>
  )
}

type QuestionCardProps = {
  question: ShownQuestion
  recording: boolean
  leftMs?: number
  audioUrl?: string
  audioFailed?: boolean
  autoPlay?: boolean
  // false when the card sits behind a dialog and the dialog owns the page heading
  heading?: boolean
  children: ReactNode
}

// The question with its timer and answer controls; the timer keeps its slot before recording starts
export function QuestionCard({ question, recording, leftMs = MAX_ANSWER_MS, audioUrl = '', audioFailed = false, autoPlay = true, heading = true, children }: QuestionCardProps) {
  const audio = useRef<HTMLAudioElement>(null)
  function replay() {
    if (!audio.current) return
    audio.current.currentTime = 0
    void audio.current.play()
  }
  const left = formatLeft(leftMs)
  return (
    <section className="card none" aria-labelledby="q-t">
      <div className="row-between">
        <span className="row">
          <Chip kind="primary">면접 질문</Chip>
          <Chip label="역량">{question.competency}</Chip>
        </span>
        <span className="row">
          <span className="timer" role="timer" aria-label={`남은 시간 ${left}`} hidden={!recording}>
            {left}
          </span>
          {audioUrl && <audio ref={audio} src={audioUrl} autoPlay={autoPlay} aria-label="질문 음성" />}
          <button type="button" className="btn" onClick={replay} disabled={!audioUrl}>
            질문 다시 듣기
          </button>
        </span>
      </div>
      {heading ? (
        <h1 id="q-t" className="question q-line" tabIndex={-1}>
          {question.text}
        </h1>
      ) : (
        <p id="q-t" className="question q-line">
          {question.text}
        </p>
      )}
      {/* PRD 5: when TTS fails the question is shown as text only */}
      {audioFailed && <p className="sub">질문 음성을 불러오지 못했어요. 질문 글을 보고 답해 주세요.</p>}
      {children}
    </section>
  )
}
