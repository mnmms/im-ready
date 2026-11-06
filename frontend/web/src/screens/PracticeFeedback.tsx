import { mockAnswer } from '../api/mock'
import type { Metrics, Star } from '../api/types'
import { Chip } from '../components/Layout'
import { useQuestions } from '../questions'
import { to } from '../router'
import { goToQuestion, MAX_ATTEMPTS, useEndPractice, useSession } from '../session'
import { visionView } from '../vision/guide'
import { PracticeBody, PracticeHeader } from './Practice'

const STAR_LABELS: [keyof Star, string][] = [
  ['s', '상황'],
  ['t', '과제'],
  ['a', '행동'],
  ['r', '결과'],
]
// Canvas sample for the gaze and posture rows when the screen is opened without a session
const SAMPLE_VISION = { gaze: '정면 응시 81% · 시선 이탈 1회', posture: '어깨 수평 기울기 1.2° · 머리 기울기 0.8° · 기운 시간 6%', tip: '' }

const NOT_MEASURED = '측정하지 못했어요'

const fillerText = (items: Metrics['filler_words']['items']) =>
  Object.entries(items)
    .map(([word, n]) => `${word} ${n}`)
    .join(' · ') || '없음'

// [name, value, flagged]. Only tone and tremor have a backend flag (ARCHITECTURE 음성 지표 계산 규칙)
function deliveryRows(m: Metrics, prev: { speech_rate_wpm: number | null; filler_count: number } | null) {
  const rate = m.speech_rate_wpm === null ? NOT_MEASURED : `분당 ${Math.round(m.speech_rate_wpm)}단어`
  const rows: [string, string, boolean][] = [
    ['떨림', m.tremor ? `음높이 ${m.tremor.jitter_pct}% · 크기 ${m.tremor.shimmer_pct}%` : NOT_MEASURED, m.tremor?.flag === 'high'],
    ['톤', m.tone ? `변동 ${m.tone.f0_std_semitone}반음` : NOT_MEASURED, m.tone?.flag === 'high'],
    ['말 속도', prev?.speech_rate_wpm != null ? `${rate} (지난 ${Math.round(prev.speech_rate_wpm)})` : rate, false],
    ['멈춤', `${m.pauses.count}회 · 가장 긴 멈춤 ${m.pauses.max_sec}초`, false],
    ['습관어', prev ? `${fillerText(m.filler_words.items)} (지난 ${prev.filler_count}회)` : fillerText(m.filler_words.items), false],
    ['음량', m.volume ? `변동 ${m.volume.std_db}dB` : NOT_MEASURED, false],
  ]
  return rows
}

export default function PracticeFeedback() {
  const { session, questions, index, question: q } = useQuestions()
  const { answers } = useSession()
  const finish = useEndPractice()
  // The design sample when the screen is opened without a session, like the sample questions
  const a = answers[q.id]?.at(-1) ?? (session ? null : mockAnswer(2))

  if (!a) {
    return (
      <div className="screen">
        <PracticeHeader />
        <main className="container">
          <h1 tabIndex={-1}>아직 이 질문에 답하지 않았어요</h1>
          <a className="btn-primary self-start" href={to('practice')}>
            질문으로 돌아가기
          </a>
        </main>
      </div>
    )
  }

  const tries = a.attempt
  const left = Math.max(0, MAX_ATTEMPTS - tries)
  const last = index === questions.length - 1
  const { score, comment, evidence } = a.evaluation.competency
  const prev = a.feedback?.previous_attempt ?? null
  const diff = prev ? score - prev.score : 0
  // F10-3: gaze and posture of this attempt from the answer response (numbers and a guide, not a score)
  const vision = session ? visionView(a.vision) : SAMPLE_VISION
  const rows: [string, string, boolean][] = [...deliveryRows(a.metrics, prev), ['시선', vision.gaze, false], ['자세', vision.posture, false]]
  const focus = rows.find((r) => r[2])

  function next() {
    goToQuestion(index + 1)
    location.hash = to('practice')
  }

  return (
    <div className="modal-host">
      <div className="screen" inert aria-hidden="true">
        <PracticeHeader />
        <div className="container">
          <PracticeBody backdrop />
        </div>
      </div>
      <main className="overlay">
        <div className="dialog dialog-wide" role="dialog" aria-modal="true" aria-labelledby="fb-t" aria-describedby="fb-q">
          <div className="dialog-head">
            <div className="stack-sm">
              <div className="row">
                <Chip kind="primary">질문 {index + 1}</Chip>
                <Chip label="역량">{q.competency}</Chip>
                <Chip kind="primary">
                  시도 {tries} / {MAX_ATTEMPTS}
                </Chip>
              </div>
              <h1 id="fb-t" tabIndex={-1}>
                답변 피드백
              </h1>
              <p id="fb-q" className="sub">
                {q.text}
              </p>
            </div>
            {/* Closing keeps the same question on screen; retry does the same and the user starts the next attempt there */}
            <a className="btn" href={to('practice')} aria-label="피드백을 닫고 같은 질문 화면에 머무르기">
              닫기
            </a>
          </div>
          <div className="fit-row">
            <section className="card flex-4" aria-labelledby="score-t">
              <div className="stack-sm">
                <h2 id="score-t">{q.competency} 역량 (답변 내용)</h2>
                <span className="sub">BARS 루브릭 기준 1~5점</span>
              </div>
              <span className="row">
                <span className="score">
                  {score}
                  <small> / 5</small>
                </span>
                {prev && (
                  <Chip kind={diff > 0 ? 'ok' : diff < 0 ? 'warn' : ''}>
                    {diff === 0 ? '지난 시도와 같아요' : `지난 시도보다 ${diff > 0 ? '+' : ''}${diff}`}
                  </Chip>
                )}
              </span>
              <p className="sub">{comment}</p>
              {evidence[0] && <p className="quote">“{evidence[0]}”</p>}
              <div className="stack-sm">
                <h3>답변 구조 (STAR)</h3>
                <div className="chips">
                  {STAR_LABELS.map(([key, label]) => (
                    <Chip key={key} kind={a.evaluation.star[key] ? 'ok' : 'err'}>
                      {a.evaluation.star[key] ? '✓' : '✕'} {label}
                    </Chip>
                  ))}
                </div>
              </div>
              <details>
                <summary>내 답변 보기</summary>
                <p className="quote">{a.transcript.text}</p>
              </details>
            </section>
            <section className="card flex-8" aria-label="피드백">
              {prev && (
                <div className="inset">
                  <strong>지난 시도와 비교</strong>
                  <p className="prose">{prev.summary}</p>
                </div>
              )}
              {a.feedback ? (
                <>
                  {a.feedback.strengths.length > 0 && (
                    <div className="inset tone-ok">
                      <h3>잘한 점이에요</h3>
                      {a.feedback.strengths.map((s) => (
                        <p key={s} className="prose">
                          {s}
                        </p>
                      ))}
                    </div>
                  )}
                  <div className="stack-sm">
                    {a.feedback.improvements.length > 0 && <h3>다음 답변에서 채워 보세요</h3>}
                    {a.feedback.improvements.map((s) => (
                      <p key={s} className="prose">
                        {s}
                      </p>
                    ))}
                    <div className="inset tone-ok">
                      <strong>다음 답변에서 해 볼 것</strong>
                      <p className="voice">{a.feedback.guide}</p>
                    </div>
                  </div>
                </>
              ) : (
                <p className="sub">이번 답변의 피드백은 없어요.</p>
              )}
            </section>
            <section className="card flex-5" aria-labelledby="voice-t">
              <div className="stack-sm">
                <h2 id="voice-t">말하기와 시선</h2>
                <span className="sub">점수에 더하지 않았어요.</span>
              </div>
              {focus && (
                <div className="stack-sm">
                  <h3>이번에 신경 쓸 것</h3>
                  <div className="stack-sm">
                    <span className="row-between">
                      <strong>{focus[0]}</strong>
                      <Chip kind="warn">{focus[1]}</Chip>
                    </span>
                    <span className="sub">이번 답변에서 크게 나타났어요.</span>
                  </div>
                </div>
              )}
              <div className="stack-sm">
                <h3>{focus ? '다른 지표' : '지표'}</h3>
                <ul className="stack-sm">
                  {rows
                    .filter((r) => r !== focus)
                    .map(([name, value]) => (
                      <li key={name} className="stack-sm">
                        <strong>{name}</strong>
                        <span className="sub">{value}</span>
                      </li>
                    ))}
                </ul>
                {vision.tip && <p className="sub">{vision.tip}</p>}
              </div>
            </section>
          </div>
          <div className="row dialog-actions">
            {left > 0 ? (
              <a className="btn-primary" href={to('practice')}>
                다시 말하기 ({left}번 남음)
              </a>
            ) : (
              <button type="button" className="btn-primary" disabled>
                다시 말하기 (5번 모두 함)
              </button>
            )}
            {!last && (
              <button type="button" className="btn" onClick={next}>
                다음 질문
              </button>
            )}
            <a className="btn" href={to('practice/report')}>
              질문 리포트 보기
            </a>
            <button type="button" className="btn" onClick={finish.end}>
              연습 마치기
            </button>
            {finish.error && (
              <p role="alert" className="error">
                {finish.error}
              </p>
            )}
          </div>
        </div>
      </main>
    </div>
  )
}
