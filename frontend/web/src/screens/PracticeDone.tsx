import { mockAnswer } from '../api/mock'
import { Chip, FlowHeader, PageTitle } from '../components/Layout'
import { useQuestions } from '../questions'
import { to } from '../router'
import { goToQuestion, restartPractice, useSession } from '../session'

export default function PracticeDone() {
  const { session, questions } = useQuestions()
  const { draft, answers } = useSession()
  // POST /sessions/{id}/end returns no per-question summary, so this comes from the answers of this visit.
  // The design sample when the screen is opened without a session, like the sample questions
  const results = questions.map((q, i) => (session ? (answers[q.id] ?? []) : i % 2 ? [] : [mockAnswer(1), mockAnswer(2)]))
  const answered = results.filter((r) => r.length).length

  return (
    <div className="screen">
      <FlowHeader
        step={4}
        meta={
          <>
            <Chip>{draft.persona === 'strict' ? '엄격한 관리자' : '친절한 관리자'}</Chip>
            <Chip kind="primary">질문 {questions.length}개</Chip>
          </>
        }
      />
      <main className="container">
        <PageTitle
          className="none"
          title="오늘 연습을 마쳤어요"
          lead={`질문 ${answered}개에 답하고 ${questions.length - answered}개는 건너뛰었어요. 연습은 점수를 합치지 않고 질문마다 리포트로 보여줘요.`}
        />
        <section className="card fit" aria-labelledby="done-t">
          <h2 id="done-t">답한 질문</h2>
          <ol className="item-list stack-sm fit-list">
            {questions.map((q, i) => {
              const r = results[i]
              const firstScore = r[0]?.evaluation.competency.score
              const lastScore = r.at(-1)?.evaluation.competency.score
              return (
                <li key={q.id}>
                  <span className="stack-sm grow-wrap">
                    <span className="row">
                      <Chip label="역량">{q.competency}</Chip>
                      <Chip kind={r.length ? 'ok' : 'warn'}>{r.length ? '답함' : '건너뜀'}</Chip>
                      {r.length > 0 && <Chip>시도 {r.length}회</Chip>}
                    </span>
                    <span>{q.text}</span>
                  </span>
                  {r.length > 0 && (
                    <span className="row">
                      <strong>{r.length > 1 ? `${firstScore} → ${lastScore} / 5` : `${lastScore} / 5`}</strong>
                      <a className="btn" href={to('practice/report')} onClick={() => goToQuestion(i)}>
                        질문 리포트
                      </a>
                    </span>
                  )}
                </li>
              )
            })}
          </ol>
          <div className="row none">
            <a className="btn-primary" href={to('setup')}>
              실전 면접으로 확인하기
            </a>
            {/* The ended session takes no more answers; a new one has new questions until the question reuse rule is decided */}
            {session && (
              <a className="btn" href={to('prepare/routine')} onClick={restartPractice}>
                새 질문으로 다시 연습하기
              </a>
            )}
          </div>
        </section>
      </main>
    </div>
  )
}
