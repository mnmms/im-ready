import { Chip, FlowHeader, Placeholder } from '../components/Layout'
import { to } from '../router'
import { QUESTIONS } from './sample'

// TODO(F4-2): attempts come from GET /sessions/{id}/questions/{qid}/report
// [attempt, date, speech rate, pauses and the longest pause, fillers, gaze]
const ATTEMPTS = [
  ['1회', '10.25', 165, '7회 · 4.8초', '음 5 · 어 2', '64%'],
  ['2회', '10.25', 158, '6회 · 4.1초', '음 4 · 어 2', '70%'],
  ['3회', '10.26', 146, '5회 · 3.4초', '음 3 · 어 2', '81%'],
  ['4회', '10.26', 138, '3회 · 1.6초', '음 1', '86%'],
]

export default function QuestionReport() {
  return (
    <div className="screen">
      <FlowHeader
        step={4}
        meta={
          <>
            <Chip>친절한 관리자</Chip>
            <Chip kind="primary">질문 1 / 5</Chip>
          </>
        }
      />
      <main className="container">
        <section className="stack-sm none" aria-labelledby="qr-t">
          <div className="row">
            <Chip kind="primary">질문 1</Chip>
            <Chip label="역량">{QUESTIONS[0].competency}</Chip>
          </div>
          <h1 id="qr-t" className="page-title" tabIndex={-1}>
            질문 리포트
          </h1>
          {/* Whether attempts keep counting across sessions is still open (question reuse rule) */}
          <p className="lead">같은 질문을 4번 연습한 흐름이에요. 날짜가 달라도 시도 횟수는 이어서 세요.</p>
        </section>
        <div className="fit-row fit">
          <div className="fit-col flex-7">
            <section className="card fill" aria-labelledby="trend-t">
              <div className="row-between">
                <h2 id="trend-t">시도별 내용 점수</h2>
                <Chip kind="ok">2점 → 4점</Chip>
              </div>
              {/* TODO(F4-2): line chart of the score per attempt */}
              <Placeholder label="시도별 점수 추이 차트" task="F4-2" className="chart fill" />
            </section>
            <section className="card none" aria-labelledby="voice-t">
              <h2 id="voice-t">말하기와 시선 변화</h2>
              <div className="table-wrap">
                <table>
                  <caption className="sr-only">시도별 말하기와 시선 변화</caption>
                  <thead>
                    <tr>
                      <th>시도</th>
                      <th>말 속도(분당 단어)</th>
                      <th>멈춤 · 가장 긴 멈춤</th>
                      <th>습관어</th>
                      <th>정면 응시</th>
                    </tr>
                  </thead>
                  <tbody>
                    {ATTEMPTS.map(([n, date, speed, pause, habit, gaze]) => (
                      <tr key={n}>
                        <td>
                          <span className="row">
                            {n}
                            <Chip>{date}</Chip>
                          </span>
                        </td>
                        <td>{speed}</td>
                        <td>{pause}</td>
                        <td>{habit}</td>
                        <td>{gaze}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>
          </div>
          <section className="card flex-5" aria-labelledby="last-t">
            <div className="row">
              <h2 id="last-t">마지막 시도 피드백</h2>
              <Chip>4 / 5</Chip>
            </div>
            <p className="voice">{QUESTIONS[0].text}</p>
            <div className="stack-sm">
              <h3>잘한 점</h3>
              <p className="prose">원인 → 조치 → 결과(정확도 71% → 84%)까지 한 흐름으로 말했어요.</p>
              <p className="quote">“라벨을 정리한 뒤 정확도가 71%에서 84%로 올랐습니다.”</p>
            </div>
            <div className="stack-sm">
              <h3>다음에 고칠 점</h3>
              <p className="prose">이 경험에서 배운 점을 한 문장으로 덧붙이면 5점 기준에 가까워져요.</p>
            </div>
            <div className="row">
              <a className="btn-primary" href={to('practice')}>
                다른 질문 연습하기
              </a>
              <a className="btn" href={to('setup')}>
                실전 도전하기
              </a>
              <a className="btn" href={to('practice')}>
                이 질문 다시 연습 (1번 남음)
              </a>
            </div>
          </section>
        </div>
      </main>
    </div>
  )
}
