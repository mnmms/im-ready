import { useState } from 'react'
import { QuestionCard, Stage } from '../components/Interview'
import { Chip, FlowHeader } from '../components/Layout'
import { to } from '../router'
import { QUESTIONS } from './sample'

export default function Real() {
  const [recording, setRecording] = useState(false)
  const q = QUESTIONS[0]
  return (
    <div className="screen">
      <FlowHeader
        step={3}
        meta={
          <>
            <Chip>엄격한 관리자</Chip>
            <Chip kind="primary">질문 1 / 5</Chip>
          </>
        }
      />
      <main className="container">
        <div className="cols fit-row fit">
          <div className="col-main">
            <Stage task="F5-2" />
            <QuestionCard competency={q.competency} text={q.text} recording={recording}>
              {/* TODO(F5-2, F2-3): record the answer; the next question starts at 2 min or 10s of silence */}
              <div className="ctl">
                {recording ? (
                  <a className="btn-primary" href={to('finish')}>
                    답변 완료하고 다음 질문
                  </a>
                ) : (
                  <button type="button" className="btn-primary" onClick={() => setRecording(true)}>
                    시작하기
                  </button>
                )}
              </div>
            </QuestionCard>
          </div>
          <aside className="card col-side" aria-labelledby="order-t">
            <h2 id="order-t">질문 순서</h2>
            <ol className="item-list stack-sm fit-list">
              {QUESTIONS.map((x, i) => (
                <li key={x.text} aria-current={i === 0 ? 'true' : undefined}>
                  <span>
                    <strong>{i + 1}</strong> {x.competency}
                  </span>
                  <Chip kind={i === 0 ? 'primary' : ''}>{i === 0 ? '지금 답변 중' : '대기'}</Chip>
                </li>
              ))}
            </ol>
            <p className="sub">
              실전에서는 답변 중 피드백이 보이지 않아요. 2분이 지나거나 10초 동안 말이 없으면 다음 질문으로 넘어가요.
              모두 끝나면 종합 리포트를 드려요.
            </p>
          </aside>
        </div>
      </main>
    </div>
  )
}
