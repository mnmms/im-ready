import { useState } from 'react'
import { Chip } from '../components/Layout'
import { useQuestions } from '../questions'
import { to } from '../router'
import { errorMessage, finishSession, goToQuestion, MAX_ATTEMPTS, useSession } from '../session'
import { visionView } from '../vision/guide'
import { PracticeBody, PracticeHeader } from './Practice'

// TODO(F4-2): all values come from POST /sessions/{id}/answers (evaluation, feedback, metrics)
const STAR = [
  ['상황', true],
  ['과제', true],
  ['행동', true],
  ['결과', false],
] as const

// Only one delivery point to work on this time; the rest are listed with their values
const FOCUS = { name: '멈춤', value: '5회 · 가장 긴 멈춤 3.4초', tip: '결과를 말하기 직전에 길게 멈췄어요. 결과를 미리 한 문장으로 정해 두세요.' }
const OTHERS = [
  ['말 속도', '분당 146단어 (지난 165)'],
  ['습관어', '음 3 · 어 2'],
  ['떨림', '조금 있음'],
  ['음량', '고르게 유지'],
  ['톤', '일정'],
]
// Canvas sample for the gaze and posture rows when the screen is opened without a session
const SAMPLE_VISION = { gaze: '정면 응시 81% · 시선 이탈 1회', posture: '어깨 수평 기울기 1.2° · 두부 측방 경사 0.8° · 기운 시간 6%', tip: '' }

export default function PracticeFeedback() {
  const { questions, index, question: q } = useQuestions()
  const { attempts, session, results } = useSession()
  const [error, setError] = useState('')
  const tries = attempts[q.id] ?? 1
  // F10-3: gaze and posture of this attempt from the answer response (numbers and a guide, not a score)
  const vision = session ? visionView(results[q.id]?.at(-1)?.vision) : SAMPLE_VISION
  const left = Math.max(0, MAX_ATTEMPTS - tries)
  const last = index === questions.length - 1

  function next() {
    goToQuestion(index + 1)
    location.hash = to('practice')
  }

  // Ends the session (POST /sessions/{id}/end) before the practice summary
  async function end() {
    setError('')
    try {
      await finishSession('user_stop')
      location.hash = to('practice/done')
    } catch (e) {
      setError(errorMessage(e))
    }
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
                  3<small> / 5</small>
                </span>
                <Chip kind="ok">지난 시도보다 +1</Chip>
              </span>
              <p className="sub">3점 기준: 원인을 찾은 과정과 행동은 구체적이지만, 결과를 수치나 변화로 보여주지 못했어요.</p>
              <div className="stack-sm">
                <h3>답변 구조 (STAR)</h3>
                <div className="chips">
                  {STAR.map(([label, ok]) => (
                    <Chip key={label} kind={ok ? 'ok' : 'err'}>
                      {ok ? '✓' : '✕'} {label}
                    </Chip>
                  ))}
                </div>
              </div>
              <details>
                <summary>내 답변 보기</summary>
                {/* TODO(F4-2): transcript.text of this attempt */}
                <p className="quote">답변 전사가 여기에 표시돼요.</p>
              </details>
            </section>
            <section className="card flex-8" aria-label="피드백">
              <div className="inset tone-ok">
                <h3>잘한 점이에요</h3>
                <p className="prose">원인을 데이터로 확인한 과정이 분명해요.</p>
                <p className="quote">“클래스별 정확도를 나눠 보니 부정 리뷰에서만 성능이 낮았고, 라벨이 섞여 있는 걸 확인했습니다.”</p>
              </div>
              <div className="stack-sm">
                <h3>이것 하나만 고치면 더 좋아져요</h3>
                <p className="prose">개선 결과가 빠졌어요.</p>
                <p className="quote">“라벨을 다시 정리하고 학습을 다시 돌렸습니다.”</p>
                <div className="inset tone-ok">
                  <strong>이렇게 바꿔 말하면 좋아요</strong>
                  <p className="voice">&quot;라벨을 정리한 뒤 정확도가 71%에서 84%로 올랐습니다.&quot;</p>
                </div>
              </div>
            </section>
            <section className="card flex-5" aria-labelledby="voice-t">
              <div className="stack-sm">
                <h2 id="voice-t">말하기와 시선</h2>
                <span className="sub">점수에 더하지 않았어요.</span>
              </div>
              <div className="stack-sm">
                <h3>이번에 신경 쓸 것</h3>
                <div className="stack-sm">
                  <span className="row-between">
                    <strong>{FOCUS.name}</strong>
                    <Chip kind="warn">{FOCUS.value}</Chip>
                  </span>
                  <span className="sub">{FOCUS.tip}</span>
                </div>
              </div>
              <div className="stack-sm">
                <h3>다른 지표</h3>
                <ul className="grid grid-sm">
                  {[...OTHERS, ['시선', vision.gaze], ['자세', vision.posture]].map(([name, value]) => (
                    <li key={name} className="inset">
                      <strong>{name}</strong>
                      <span className="sub">{value}</span>
                    </li>
                  ))}
                </ul>
                {vision.tip && <p className="sub">{vision.tip}</p>}
              </div>
            </section>
          </div>
          {/* TODO(F4-2): the evaluation, feedback and metrics above come from POST /sessions/{id}/answers */}
          <div className="row">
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
            <button type="button" className="btn" onClick={end}>
              연습 마치기
            </button>
          </div>
          {error && (
            <p role="alert" className="error">
              {error}
            </p>
          )}
        </div>
      </main>
    </div>
  )
}
