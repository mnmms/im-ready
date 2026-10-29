import { useEffect, useState } from 'react'
import { PageTitle } from '../components/Layout'
import { PrepHeader } from '../components/Prep'
import { to } from '../router'
import { startSession, useSession } from '../session'

const STEPS = ['이력서와 공고 분석', '선택한 면접 모드·면접관 설정', '면접 질문 생성']
const STEP_MS = 1500

const Check = () => (
  <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <path d="M5 12l5 5 9-10" />
  </svg>
)

export default function Routine() {
  const { session, creating, error, draft } = useSession()
  // POST /sessions has no progress events: the first steps tick by, the last one waits for the session
  const [shown, setShown] = useState(0)
  useEffect(() => {
    if (shown >= STEPS.length - 1) return
    const id = setTimeout(() => setShown((d) => d + 1), STEP_MS)
    return () => clearTimeout(id)
  }, [shown])
  const done = session ? STEPS.length : shown
  const notStarted = !session && !creating && !error

  return (
    <div className="screen">
      <PrepHeader />
      <main className="container narrow wide">
        <PageTitle title="면접 준비 중이에요" lead="잠시만 기다려 주세요. 면접을 하나씩 준비하고 있어요." />
        <section className="card" aria-label="준비 진행 상황">
          <ol className="steps-progress" aria-live="polite">
            {STEPS.map((label, i) => {
              const state = i < done ? 'done' : i === done && !error ? 'running' : 'waiting'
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
                disabled={!session}
                onClick={() => (location.hash = to(draft.mode === 'real' ? 'real' : 'practice'))}
              >
                {session ? '면접 시작' : '질문 만드는 중…'}
              </button>
            )}
          </div>
        </section>
      </main>
    </div>
  )
}
