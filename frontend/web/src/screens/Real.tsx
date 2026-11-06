import { useState } from 'react'
import { useAnswer } from '../answer'
import { QuestionCard, Stage } from '../components/Interview'
import { useQuestions } from '../questions'
import { Chip, FlowHeader } from '../components/Layout'
import { to } from '../router'
import { addAnswer, errorMessage, finishSession, goToQuestion, useSession } from '../session'

const PERSONA_LABELS = { friendly: '친절한 관리자', strict: '엄격한 관리자' }

export default function Real() {
  const { draft } = useSession()
  const { session, questions, index, question } = useQuestions()
  const [endError, setEndError] = useState('')
  const last = index === questions.length - 1

  // Ends the session after the last answer, then the analysis screen (F5-2 builds the report)
  async function end() {
    setEndError('')
    try {
      await finishSession('user_stop')
      location.hash = to('finish')
    } catch (e) {
      setEndError(errorMessage(e))
    }
  }

  // Real mode moves on by itself once the answer is uploaded (no feedback in between)
  const answer = useAnswer(session?.session_id ?? null, question.id, (result) => {
    addAnswer(question.id, result) // the report reads each answer's vision (F10-3)
    if (last) void end()
    else goToQuestion(index + 1)
  })
  const recording = answer.phase === 'recording'
  const error = answer.error || endError

  return (
    <div className="screen">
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
      <main className="container">
        <div className="cols fit-row fit">
          <div className="col-main">
            <Stage />
            <QuestionCard question={question} recording={recording} leftMs={answer.leftMs} audioUrl={answer.audioUrl} audioFailed={answer.audioFailed}>
              <div className="ctl">
                {recording ? (
                  <button type="button" className="btn-primary" onClick={answer.stop}>
                    {last ? '답변 완료하고 면접 마치기' : '답변 완료하고 다음 질문'}
                  </button>
                ) : answer.phase === 'uploading' || answer.phase === 'uploaded' ? (
                  <button type="button" className="btn-primary" disabled>
                    답변 올리는 중…
                  </button>
                ) : answer.phase === 'failed' ? (
                  <>
                    {answer.canRetryUpload && (
                      <button type="button" className="btn-primary" onClick={answer.retryUpload}>
                        다시 올리기
                      </button>
                    )}
                    <button type="button" className={answer.canRetryUpload ? 'btn' : 'btn-primary'} onClick={answer.start}>
                      다시 녹음
                    </button>
                  </>
                ) : endError ? (
                  <button type="button" className="btn-primary" onClick={end}>
                    면접 마치기 다시 시도
                  </button>
                ) : (
                  <button type="button" className="btn-primary" onClick={answer.start} disabled={!session}>
                    시작하기
                  </button>
                )}
              </div>
              {!session && (
                <p className="sub">
                  시안 질문이에요. <a href={to('upload')}>서류 업로드</a>부터 시작하면 내 질문으로 녹음할 수 있어요.
                </p>
              )}
              {error && (
                <p role="alert" className="error">
                  {error}
                </p>
              )}
            </QuestionCard>
          </div>
          <aside className="card col-side" aria-labelledby="order-t">
            <h2 id="order-t">질문 순서</h2>
            <ol className="item-list stack-sm fit-list">
              {questions.map((x, i) => (
                <li key={x.id} aria-current={i === index ? 'true' : undefined}>
                  <span>
                    <strong>{i + 1}</strong> {x.competency}
                  </span>
                  <Chip kind={i === index ? 'primary' : i < index ? 'ok' : ''}>{i === index ? '지금 답변 중' : i < index ? '답변 완료' : '대기'}</Chip>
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
