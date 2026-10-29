import { Chip, Gnb, PageTitle, Placeholder } from '../components/Layout'
import { to } from '../router'
import { QUESTIONS } from './sample'

// TODO(F7-2): all values come from GET /history?job= (sessions, trends); the job switch reloads it
const JOBS = [
  { id: 'ai_engineer', name: 'AI 엔지니어' },
  { id: 'data_scientist', name: '데이터 사이언티스트' },
]

const SUMMARY = [
  ['반복 강점', '기술 깊이', 'ok'],
  ['반복 약점', '데이터 이해', 'warn'],
] as const

// fillers are per 100 words so answers of different length compare fairly
const METRICS = [
  ['말 속도(분당 단어)', '165', '158', '152'],
  ['습관어(100단어당)', '9.3회', '7.4회', '5.8회'],
  ['가장 긴 멈춤', '5.1초', '4.6초', '4.2초'],
  ['정면 응시', '70%', '78%', '84%'],
]

// [question, competency, tries, dates, score range]
const PRACTICED = [
  ['모델 성능 문제를 찾아 개선한 경험', '문제 해결', '4회', '10.25~10.26', '2 → 4'],
  ['RAG 검색 품질 개선', '기술 깊이', '1회', '10.25', '4'],
  ['학습 데이터 품질 문제', '데이터 이해', '2회', '10.25', '2 → 2'],
]

const SESSIONS = [
  ['26.10.26', '엄격한 관리자', [3, 4, 2, 3, 4]],
  ['26.10.25', '친절한 관리자', [2, 3, 2, 3, 3]],
  ['26.10.24', '친절한 관리자', [2, 3, 2, 3, 3]],
] as const

export default function History() {
  const job = JOBS[0].id
  return (
    <div className="screen">
      <Gnb active="history" />
      <main className="container">
        <div className="row-between none">
          <PageTitle title="면접 기록" lead="실전 회차별 점수와 연습한 질문의 변화를 직무별로 봐요." />
          <nav className="row" aria-label="직무 선택">
            {JOBS.map((j) => (
              <a key={j.id} className={j.id === job ? 'btn-primary' : 'btn'} href={to('history')} aria-current={j.id === job ? 'page' : undefined}>
                {j.name}
              </a>
            ))}
          </nav>
        </div>
        <div className="fit-row fit-auto">
          <section className="card col" aria-labelledby="trend-t">
            <div className="row-between">
              <h2 id="trend-t">역량 추이</h2>
              <span className="row">
                {SUMMARY.map(([label, name, kind]) => (
                  <Chip key={label} kind={kind}>
                    {label}: {name}
                  </Chip>
                ))}
              </span>
            </div>
            <p className="row-between">
              <span>&quot;데이터 이해&quot;가 최근 실전 2번 연속 가장 낮아요.</span>
              <a className="btn-primary" href={to('practice')}>
                이 역량 질문 연습하기
              </a>
            </p>
            {/* TODO(F7-2): line chart of competency scores per real session */}
            <Placeholder label="역량별 점수 추이 차트" task="F7-2" className="chart fill" />
          </section>
          <section className="card col dense" aria-labelledby="voice-t">
            <h2 id="voice-t">말하기와 시선 변화 (실전)</h2>
            <div className="table-wrap">
              <table>
                <caption className="sr-only">실전 회차별 말하기와 시선 지표</caption>
                <thead>
                  <tr>
                    <th>지표</th>
                    <th>10.24</th>
                    <th>10.25</th>
                    <th>10.26</th>
                  </tr>
                </thead>
                <tbody>
                  {METRICS.map(([name, ...vals]) => (
                    <tr key={name}>
                      <td>{name}</td>
                      {vals.map((v, i) => (
                        <td key={i}>{v}</td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        </div>
        <div className="fit-row fit-auto">
          <section className="card dense flex-7" aria-labelledby="sess-t">
            <h2 id="sess-t">실전 회차</h2>
            <div className="table-wrap">
              <table>
                <caption className="sr-only">실전 면접 회차 목록</caption>
                <thead>
                  <tr>
                    <th>날짜</th>
                    <th>모드</th>
                    <th>면접관</th>
                    <th>역량 점수</th>
                    <th>
                      <span className="sr-only">리포트</span>
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {SESSIONS.map(([date, persona, scores]) => (
                    <tr key={date}>
                      <td>{date}</td>
                      <td>실전용</td>
                      <td>{persona}</td>
                      <td>
                        <span className="chips">
                          {scores.map((s, i) => (
                            <Chip key={QUESTIONS[i].competency}>
                              {QUESTIONS[i].competency} {s}
                            </Chip>
                          ))}
                        </span>
                      </td>
                      <td>
                        <a className="btn" href={to('report')}>
                          리포트 보기
                        </a>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
          <section className="card flex-5" aria-labelledby="prac-t">
            <h2 id="prac-t">연습한 질문</h2>
            <ul className="item-list stack-sm">
              {PRACTICED.map(([name, competency, tries, dates, range]) => (
                <li key={name}>
                  <span className="stack-sm grow-wrap">
                    <strong>{name}</strong>
                    <span className="chips">
                      <Chip label="역량">{competency}</Chip>
                      <Chip>{tries}</Chip>
                      <Chip>{dates}</Chip>
                    </span>
                  </span>
                  <span className="row">
                    <strong>{range}</strong>
                    <a className="btn" href={to('improve')}>
                      비교 보기
                    </a>
                  </span>
                </li>
              ))}
            </ul>
          </section>
        </div>
      </main>
    </div>
  )
}
