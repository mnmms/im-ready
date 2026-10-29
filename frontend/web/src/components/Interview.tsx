import type { ReactNode } from 'react'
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
  competency: string
  text: string
  recording: boolean
  // false when the card sits behind a dialog and the dialog owns the page heading
  heading?: boolean
  children: ReactNode
}

// The question with its timer and answer controls; the timer keeps its slot before recording starts
export function QuestionCard({ competency, text, recording, heading = true, children }: QuestionCardProps) {
  return (
    <section className="card none" aria-labelledby="q-t">
      <div className="row-between">
        <span className="row">
          <Chip kind="primary">면접 질문</Chip>
          <Chip label="역량">{competency}</Chip>
          {/* TODO(F1-4): the resume item the question was built from (resume_basis) */}
          <Chip label="이력서">감성 분류 모델 졸업 프로젝트</Chip>
        </span>
        <span className="row">
          {/* TODO(F2-3): count down from 2:00 and end the answer at 0 */}
          <span className="timer" role="timer" aria-label="남은 시간 2분" hidden={!recording}>
            02:00
          </span>
          {/* TODO(F2-3): replay the TTS audio */}
          <button type="button" className="btn">
            질문 다시 듣기
          </button>
        </span>
      </div>
      {heading ? (
        <h1 id="q-t" className="question q-line" tabIndex={-1}>
          {text}
        </h1>
      ) : (
        <p id="q-t" className="question q-line">
          {text}
        </p>
      )}
      {children}
    </section>
  )
}
