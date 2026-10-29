import { useState } from 'react'
import { useAnswer } from '../answer'
import { QuestionCard, Stage } from '../components/Interview'
import { useQuestions } from '../questions'
import { Chip, FlowHeader } from '../components/Layout'
import { to } from '../router'
import { countAttempt, goToQuestion, useSession } from '../session'

const PERSONA_LABELS = { friendly: '친절한 관리자', strict: '엄격한 관리자' }

export function PracticeHeader() {
  const { draft } = useSession()
  const { index, questions } = useQuestions()
  return (
    <FlowHeader
      step={3}
      meta={
        <>
          <Chip>{PERSONA_LABELS[draft.persona]}</Chip>
          <Chip kind="primary">
            질문 {index + 1} / {questions.length}
          </Chip>
        </>
      }
    />
  )
}

// The practice screen body; the feedback dialog shows it behind the dim with `backdrop`
export function PracticeBody({ backdrop = false }: { backdrop?: boolean }) {
  const { session, questions, index, question } = useQuestions()
  const { attempts } = useSession()
  const [guide, setGuide] = useState(false)
  // After the upload the immediate feedback opens over this screen (F4-2 fills in the evaluation)
  const answer = useAnswer(backdrop ? null : (session?.session_id ?? null), question.id, () => {
    countAttempt(question.id)
    location.hash = to('practice/feedback')
  })
  const recording = backdrop || answer.phase === 'recording'
  const last = index === questions.length - 1

  return (
    <div className="cols fit-row fit">
      <div className="col-main">
        <Stage task="F10" />
        <QuestionCard
          question={question}
          recording={recording}
          leftMs={answer.leftMs}
          audioUrl={answer.audioUrl}
          audioFailed={answer.audioFailed}
          heading={!backdrop}
        >
          <div className="ctl">
            {answer.phase === 'recording' || backdrop ? (
              <button type="button" className="btn-primary" onClick={answer.stop}>
                답변 완료
              </button>
            ) : answer.phase === 'uploading' ? (
              <button type="button" className="btn-primary" disabled>
                답변 올리는 중…
              </button>
            ) : answer.phase === 'failed' ? (
              <>
                <button type="button" className="btn-primary" onClick={answer.retryUpload}>
                  다시 올리기
                </button>
                <button type="button" className="btn" onClick={answer.start}>
                  다시 녹음
                </button>
              </>
            ) : (
              <button type="button" className="btn-primary" onClick={answer.start} disabled={!session}>
                시작하기
              </button>
            )}
            <button
              type="button"
              className="btn"
              disabled={answer.phase === 'uploading' || recording}
              onClick={() => (last ? (location.hash = to('practice/done')) : goToQuestion(index + 1))}
            >
              이 질문 건너뛰기
            </button>
            <button type="button" className="btn keep-slot" hidden={!recording} onClick={answer.restart}>
              처음부터 다시 답변
            </button>
          </div>
          {!session && !backdrop && (
            <p className="sub">
              시안 질문이에요. <a href={to('upload')}>서류 업로드</a>부터 시작하면 내 질문으로 녹음할 수 있어요.
            </p>
          )}
          {answer.error && (
            <p role="alert" className="error">
              {answer.error}
            </p>
          )}
        </QuestionCard>
      </div>
      <aside className="col-side">
        <section className="card fill" aria-labelledby="list-t">
          <div className="stack-sm">
            <h2 id="list-t">질문 목록</h2>
            <span className="sub">눌러서 바로 이동</span>
          </div>
          <ol className="item-list stack-sm fit-list">
            {questions.map((x, i) => {
              const tries = attempts[x.id] ?? 0
              return (
                <li key={x.id} aria-current={i === index ? 'true' : undefined}>
                  <button type="button" className="item-btn" disabled={recording} onClick={() => goToQuestion(i)}>
                    <span>
                      <strong>{i + 1}</strong> {x.competency}
                    </span>
                    {/* TODO(F4-2): the last score next to the attempt count */}
                    <Chip kind={i === index ? 'primary' : ''}>{tries ? `시도 ${tries}` : i === index ? '지금' : '대기'}</Chip>
                  </button>
                </li>
              )
            })}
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
                <p className="sub">2분이 지나거나 10초 동안 말이 없으면 답변이 자동으로 끝나요. 답변하는 동안 자막은 나오지 않아요.</p>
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
