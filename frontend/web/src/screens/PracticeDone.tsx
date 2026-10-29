import { Chip, FlowHeader, PageTitle } from '../components/Layout'
import { to } from '../router'
import { QUESTIONS } from './sample'

// TODO(F4-2): answered/skipped state, attempt count and first → last score come from POST /sessions/{id}/end (questions_summary)
const RESULT = [
  { tries: 4, range: '2 → 4 / 5' },
  null,
  { tries: 2, range: '2 → 2 / 5' },
  null,
  { tries: 1, range: '4 / 5' },
]

export default function PracticeDone() {
  return (
    <div className="screen">
      <FlowHeader
        step={4}
        meta={
          <>
            <Chip>친절한 관리자</Chip>
            <Chip kind="primary">질문 5개</Chip>
          </>
        }
      />
      <main className="container">
        <PageTitle
          className="none"
          title="오늘 연습을 마쳤어요"
          lead="26.10.26 · 18분 동안 연습했어요. 질문 3개에 답하고 2개는 건너뛰었어요. 연습은 점수를 합치지 않고 질문마다 리포트로 보여줘요. 기록은 면접 기록에서 다시 볼 수 있어요."
        />
        <section className="card fit" aria-labelledby="done-t">
          <h2 id="done-t">답한 질문</h2>
          <ol className="item-list stack-sm fit-list">
            {QUESTIONS.map((q, i) => {
              const r = RESULT[i]
              return (
                <li key={q.text}>
                  <span className="stack-sm grow-wrap">
                    <span className="row">
                      <Chip label="역량">{q.competency}</Chip>
                      <Chip kind={r ? 'ok' : 'warn'}>{r ? '답함' : '건너뜀'}</Chip>
                      {r && <Chip>시도 {r.tries}회</Chip>}
                    </span>
                    <span>{q.text}</span>
                  </span>
                  {r ? (
                    <span className="row">
                      <strong>{r.range}</strong>
                      <a className="btn" href={to('practice/report')}>
                        질문 리포트
                      </a>
                    </span>
                  ) : (
                    <a className="btn accent" href={to('practice')}>
                      지금 연습하기
                    </a>
                  )}
                </li>
              )
            })}
          </ol>
          <div className="row none">
            <a className="btn-primary" href={to('setup')}>
              실전 면접으로 확인하기
            </a>
            <a className="btn" href={to('practice')}>
              건너뛴 질문 연습하기
            </a>
          </div>
        </section>
      </main>
    </div>
  )
}
