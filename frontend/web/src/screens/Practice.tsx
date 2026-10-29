import { useState } from 'react'
import { QuestionCard, Stage } from '../components/Interview'
import { Chip, FlowHeader } from '../components/Layout'
import { to } from '../router'
import { QUESTIONS } from './sample'

// TODO(F4-2): questions, attempt counts, last scores and the current index come from GET /sessions/{id}
const STATUS = ['시도 3 · 최근 3점', '대기', '대기', '대기', '대기']

export const PracticeHeader = () => (
  <FlowHeader
    step={3}
    meta={
      <>
        <Chip>친절한 관리자</Chip>
        <Chip kind="primary">질문 1 / 5</Chip>
      </>
    }
  />
)

// The practice screen body; the feedback dialog shows it behind the dim with `backdrop`
export function PracticeBody({ backdrop = false }: { backdrop?: boolean }) {
  const [recording, setRecording] = useState(backdrop)
  const [guide, setGuide] = useState(false)
  const q = QUESTIONS[0]
  return (
    <div className="cols fit-row fit">
      <div className="col-main">
        <Stage task="F2-3" />
        <QuestionCard competency={q.competency} text={q.text} recording={recording} heading={!backdrop}>
          {/* TODO(F2-3): record the answer, stop on 10s of silence; TODO(F4-2): skip moves to the next question */}
          <div className="ctl">
            {recording ? (
              <a className="btn-primary" href={to('practice/feedback')}>
                답변 완료
              </a>
            ) : (
              <button type="button" className="btn-primary" onClick={() => setRecording(true)}>
                시작하기
              </button>
            )}
            <button type="button" className="btn">
              이 질문 건너뛰기
            </button>
            <button type="button" className="btn keep-slot" hidden={!recording} onClick={() => setRecording(false)}>
              처음부터 다시 답변
            </button>
          </div>
        </QuestionCard>
      </div>
      <aside className="col-side">
        <section className="card fill" aria-labelledby="list-t">
          <div className="stack-sm">
            <h2 id="list-t">질문 목록</h2>
            <span className="sub">눌러서 바로 이동</span>
          </div>
          <ol className="item-list stack-sm fit-list">
            {QUESTIONS.map((x, i) => (
              <li key={x.text} aria-current={i === 0 ? 'true' : undefined}>
                <span>
                  <strong>{i + 1}</strong> {x.competency}
                </span>
                <Chip kind={i === 0 ? 'primary' : ''}>{STATUS[i]}</Chip>
              </li>
            ))}
          </ol>
        </section>
        <section className="card none" aria-labelledby="guide-t">
          <div className="row-between guide">
            <h2 id="guide-t">답변 가이드</h2>
            <button type="button" className="btn" aria-expanded={guide} aria-controls="guide-tip" onClick={() => setGuide(!guide)}>
              {guide ? '닫기' : '보기'}
            </button>
            {guide && (
              <div id="guide-tip" className="bubble" role="note">
                <p className="sub">상황 → 과제 → 행동 → 결과 순서로 말하면 전달이 잘 돼요.</p>
                <p className="sub">지난 시도에서 결과(수치)가 빠졌어요.</p>
                <p className="sub">10초 동안 말이 없으면 답변이 자동으로 끝나요. 답변하는 동안 자막은 나오지 않아요.</p>
              </div>
            )}
          </div>
        </section>
      </aside>
    </div>
  )
}

export default function Practice() {
  return (
    <div className="screen">
      <PracticeHeader />
      <main className="container">
        <PracticeBody />
      </main>
    </div>
  )
}
