import { useEffect, useState } from 'react'
import { PageTitle } from '../components/Layout'
import { PrepHeader } from '../components/Prep'
import { getMode } from '../flow'
import { to } from '../router'

const STEPS = ['이력서와 공고 분석', '선택한 면접 모드·면접관 설정', '면접 질문 생성']

const Check = () => (
  <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <path d="M5 12l5 5 9-10" />
  </svg>
)

export default function Routine() {
  // TODO(F1-5): advance with the real POST /sessions progress instead of a 1.5s timer
  const [done, setDone] = useState(0)
  useEffect(() => {
    if (done >= STEPS.length) return
    const id = setTimeout(() => setDone((d) => d + 1), 1500)
    return () => clearTimeout(id)
  }, [done])
  return (
    <div className="screen">
      <PrepHeader />
      <main className="container narrow wide">
        <PageTitle title="면접 준비 중이에요" lead="잠시만 기다려 주세요. 면접을 하나씩 준비하고 있어요." />
        <section className="card" aria-label="준비 진행 상황">
          <ol className="steps-progress" aria-live="polite">
            {STEPS.map((label, i) => {
              const state = i < done ? 'done' : i === done ? 'running' : 'waiting'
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
          <div className="row-between actions">
            <a className="btn" href={to('prepare/face')}>
              이전
            </a>
            <a className="btn-primary" href={to(getMode() === 'real' ? 'real' : 'practice')}>
              면접 시작
            </a>
          </div>
        </section>
      </main>
    </div>
  )
}
