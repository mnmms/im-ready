import { useEffect, useState } from 'react'
import { fetchQuestionReport } from '../api/client'
import { mockQuestionReport } from '../api/mock'
import type { QuestionReport as Report } from '../api/types'
import { Chip } from '../components/Layout'
import { useQuestions } from '../questions'
import { to } from '../router'
import { errorMessage, MAX_ATTEMPTS, useSession } from '../session'
import { PracticeHeader } from './Practice'

// Fixed 5-attempt, 1~5-point frame so charts of different questions read the same; the table below holds the same numbers
function ScoreChart({ trend }: { trend: Report['trend'] }) {
  const x = (attempt: number) => 56 + (attempt - 1) * 100
  const y = (score: number) => 176 - (score - 1) * 38
  const labelled = new Set([trend[0].attempt, trend[trend.length - 1].attempt])
  return (
    <svg
      className="chart fill"
      viewBox="0 0 512 208"
      role="img"
      aria-label={`시도별 내용 점수: ${trend.map((t) => `${t.attempt}회 ${t.score}점`).join(', ')}`}
    >
      {[1, 2, 3, 4, 5].map((s) => (
        <g key={s}>
          <line x1="44" x2="468" y1={y(s)} y2={y(s)} stroke="var(--color-border)" />
          <text x="32" y={y(s) + 4} textAnchor="end" fontSize="12" fill="var(--color-text-sub)">
            {s}
          </text>
        </g>
      ))}
      {Array.from({ length: MAX_ATTEMPTS }, (_, i) => (
        <text key={i} x={x(i + 1)} y="202" textAnchor="middle" fontSize="12" fill="var(--color-text-sub)">
          {i + 1}회
        </text>
      ))}
      <polyline
        points={trend.map((t) => `${x(t.attempt)},${y(t.score)}`).join(' ')}
        fill="none"
        stroke="var(--color-primary)"
        strokeWidth="2"
        strokeLinejoin="round"
      />
      {trend.map((t) => (
        <g key={t.attempt}>
          <circle cx={x(t.attempt)} cy={y(t.score)} r="5" fill="var(--color-primary)" stroke="var(--color-surface)" strokeWidth="2">
            <title>
              {t.attempt}회 {t.score}점
            </title>
          </circle>
          {labelled.has(t.attempt) && (
            <text x={x(t.attempt)} y={y(t.score) - 12} textAnchor="middle" fontSize="13" fontWeight="600" fill="var(--color-text)">
              {t.score}점
            </text>
          )}
        </g>
      ))}
    </svg>
  )
}

// attempted_at comes in UTC; the date shown is the user's
function shortDate(iso: string) {
  const d = new Date(iso)
  return `${String(d.getMonth() + 1).padStart(2, '0')}.${String(d.getDate()).padStart(2, '0')}`
}

export default function QuestionReport() {
  const { session, index, question: q } = useQuestions()
  const { ended } = useSession()
  const sessionId = session?.session_id
  // The design sample when the screen is opened without a session, like the sample questions
  const [report, setReport] = useState<Report | null>(sessionId ? null : mockQuestionReport(q.id, 4))
  const [error, setError] = useState('')
  const [retry, setRetry] = useState(0)

  useEffect(() => {
    if (!sessionId) return
    let cancelled = false
    fetchQuestionReport(sessionId, q.id).then(
      (r) => !cancelled && setReport(r),
      (e) => !cancelled && setError(errorMessage(e)),
    )
    return () => {
      cancelled = true
    }
  }, [sessionId, q.id, retry])

  const trend = report?.trend ?? []
  const first = trend[0]
  const latest = trend[trend.length - 1]
  const left = MAX_ATTEMPTS - (report?.attempts_count ?? 0)

  return (
    <div className="screen">
      <PracticeHeader step={4} />
      <main className="container">
        <section className="stack-sm none" aria-labelledby="qr-t">
          <div className="row">
            <Chip kind="primary">질문 {index + 1}</Chip>
            <Chip label="역량">{q.competency}</Chip>
          </div>
          <h1 id="qr-t" className="page-title" tabIndex={-1}>
            질문 리포트
          </h1>
          <p className="lead">{report ? report.summary : q.text}</p>
        </section>
        {error ? (
          <div className="stack-sm">
            <p role="alert" className="error">
              {error}
            </p>
            <div className="row">
              <button
                type="button"
                className="btn-primary"
                onClick={() => {
                  setError('')
                  setRetry(retry + 1)
                }}
              >
                다시 시도
              </button>
              <a className="btn" href={to('practice')}>
                연습으로 돌아가기
              </a>
            </div>
          </div>
        ) : !report ? (
          <p role="status" className="sub">
            리포트를 만드는 중이에요…
          </p>
        ) : (
          <div className="fit-row fit">
            <div className="fit-col flex-7">
              <section className="card fill" aria-labelledby="trend-t">
                <div className="row-between">
                  <h2 id="trend-t">시도별 내용 점수</h2>
                  <Chip kind={latest.score > first.score ? 'ok' : ''}>
                    {first.score}점 → {latest.score}점
                  </Chip>
                </div>
                <ScoreChart trend={trend} />
              </section>
              <section className="card none" aria-labelledby="voice-t">
                <h2 id="voice-t">말하기 변화</h2>
                <div className="table-wrap">
                  <table>
                    <caption className="sr-only">시도별 점수와 말하기 변화</caption>
                    <thead>
                      <tr>
                        <th>시도</th>
                        <th>점수</th>
                        <th>말 속도(분당 단어)</th>
                        <th>멈춤 합계</th>
                        <th>습관어</th>
                      </tr>
                    </thead>
                    <tbody>
                      {trend.map((t) => (
                        <tr key={t.attempt}>
                          <td>
                            <span className="row">
                              {t.attempt}회<Chip>{shortDate(t.attempted_at)}</Chip>
                            </span>
                          </td>
                          <td>{t.score}</td>
                          <td>{t.speech_rate_wpm === null ? '-' : Math.round(t.speech_rate_wpm)}</td>
                          <td>{t.pause_total_sec}초</td>
                          <td>{t.filler_count}회</td>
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
                <Chip>
                  {report.attempts_count} / {MAX_ATTEMPTS}
                </Chip>
              </div>
              <p className="voice">{q.text}</p>
              <div className="chips">
                {report.weaknesses.resolved.map((w) => (
                  <Chip key={w} kind="ok">
                    ✓ {w} 보완
                  </Chip>
                ))}
                {report.weaknesses.remaining.map((w) => (
                  <Chip key={w} kind="warn">
                    {w} 남음
                  </Chip>
                ))}
              </div>
              {(report.last_feedback?.strengths.length ?? 0) > 0 && (
                <div className="stack-sm">
                  <h3>잘한 점</h3>
                  {report.last_feedback?.strengths.map((s) => (
                    <p key={s} className="prose">
                      {s}
                    </p>
                  ))}
                </div>
              )}
              {report.practice.length > 0 && (
                <div className="stack-sm">
                  <h3>다음에 고칠 점</h3>
                  {report.practice.map((p) => (
                    <div key={p.point} className="stack-sm">
                      <p className="prose">{p.point}</p>
                      <p className="quote">“{p.keep}”</p>
                      <p className="voice">{p.add}</p>
                    </div>
                  ))}
                </div>
              )}
              <div className="row">
                {ended ? (
                  <a className="btn-primary" href={to('practice/done')}>
                    연습 결과로 돌아가기
                  </a>
                ) : (
                  <>
                    <a className="btn-primary" href={to('practice')}>
                      다른 질문 연습하기
                    </a>
                    {left > 0 && (
                      <a className="btn" href={to('practice')}>
                        이 질문 다시 연습 ({left}번 남음)
                      </a>
                    )}
                  </>
                )}
                <a className="btn" href={to('setup')}>
                  실전 도전하기
                </a>
              </div>
            </section>
          </div>
        )}
      </main>
    </div>
  )
}
