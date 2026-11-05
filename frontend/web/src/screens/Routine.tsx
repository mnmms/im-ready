import { useEffect, useState } from 'react'
import { PageTitle } from '../components/Layout'
import { PrepHeader } from '../components/Prep'
import { to } from '../router'
import { startSession, useSession } from '../session'

const STEPS = [
  '제출해주신 이력서 확인 중...',
  '화상 면접실 상태 최종 점검 중...',
  '지원자 맞춤형 면접 질문지 준비 중...',
  '담당 면접관 입장 및 사전 검토 중...',
]
const STEP_MS = 700

const Check = () => (
  <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <path d="M5 12l5 5 9-10" />
  </svg>
)

export default function Routine() {
  const { session, creating, error, draft, audioReady } = useSession()
  // Steps tick one by one even when the session is already ready; a step stays running until its real work is done
  // Entering with everything already prepared shows it done at once
  const [shown, setShown] = useState(session && audioReady ? STEPS.length : 0)
  useEffect(() => {
    if (shown >= STEPS.length) return
    const id = setTimeout(() => setShown((d) => d + 1), STEP_MS)
    return () => clearTimeout(id)
  }, [shown])
  const reached = !session ? 2 : audioReady ? STEPS.length : STEPS.length - 1
  const done = Math.min(shown, reached)
  const ready = done === STEPS.length
  const notStarted = !session && !creating && !error

  return (
    <div className="screen">
      <PrepHeader />
      <main className="container narrow wide">
        <PageTitle title="면접 준비 중이에요" lead="잠시만 기다려 주세요. 면접을 하나씩 준비하고 있어요." />
        <section className="card" aria-label="준비 진행 상황">
          <ol className="steps-progress" aria-live="polite">
            {STEPS.map((label, i) => {
              // nothing runs when the questions were never asked for (e.g. the page was reloaded and the memory lost)
              const state = i < done ? 'done' : i === done && !error && !notStarted ? 'running' : 'waiting'
              return (
                <li key={label}>
                  <span className={`step-icon ${state}`} aria-hidden="true">
                    {state === 'done' && <Check />}
                  </span>
                  {label}
                  <span className="sr-only">{state === 'done' ? ' 완료' : state === 'running' ? ' 진행 중' : ' 대기'}</span>
                </li>
              )
            })}
          </ol>
          {creating && <p className="sub">이력서와 공고를 분석해 질문을 만들고 있어요. 10초 넘게 걸릴 수 있어요.</p>}
          {error && (
            <p role="alert" className="error">
              {error}
            </p>
          )}
          {notStarted && <p className="sub">면접 설정에서 &quot;준비 시작&quot;을 누르면 질문을 만들기 시작해요.</p>}
          <div className="row-between actions">
            <a className="btn" href={to(error || notStarted ? 'setup' : 'prepare/face')}>
              {error || notStarted ? '설정으로 돌아가기' : '이전'}
            </a>
            {error ? (
              <button type="button" className="btn-primary" onClick={startSession}>
                다시 시도
              </button>
            ) : (
              <button
                type="button"
                className="btn-primary"
                disabled={!ready}
                onClick={() => (location.hash = to(draft.mode === 'real' ? 'real' : 'practice'))}
              >
                {ready || notStarted ? '면접 시작' : session ? '면접관 입장 중…' : '질문 만드는 중…'}
              </button>
            )}
          </div>
        </section>
      </main>
    </div>
  )
}
