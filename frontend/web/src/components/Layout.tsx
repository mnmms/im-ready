import type { ReactNode } from 'react'
import { to, useRoute } from '../router'
import { SCREEN_TASKS } from '../tasks'

type Tab = 'interview' | 'history' | 'improve'

// `minimal` shows only the logo (login screen, before there is an account to show)
export function Gnb({ active, minimal = false }: { active?: Tab; minimal?: boolean }) {
  const link = (tab: Tab, route: string, label: string) => (
    <a href={to(route)} aria-current={active === tab ? 'page' : undefined}>
      {label}
    </a>
  )
  return (
    <header className="gnb">
      <div className="container">
        <div className="gnb-left">
          <a className="logo" href={to('upload')}>
            I&apos;m Ready
          </a>
          {!minimal && (
            <nav aria-label="주요 메뉴">
              {link('interview', 'upload', '모의 면접')}
              {link('history', 'history', '면접 기록')}
              {link('improve', 'improve', '개선 결과')}
            </nav>
          )}
        </div>
        <TaskNote />
        {!minimal && (
          <a className="gnb-account" href={to('login')} aria-label="내 계정">
            <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
              <circle cx="12" cy="8" r="4" />
              <path d="M4 21a8 8 0 0 1 16 0" />
            </svg>
            <span>내 계정</span>
          </a>
        )}
      </div>
    </header>
  )
}

const STEPS = ['면접 설정', '준비', '면접', '리포트']

export function FlowHeader({ step, meta }: { step: 1 | 2 | 3 | 4; meta?: ReactNode }) {
  return (
    <header>
      <div className="container flow-header">
        <nav aria-label="면접 진행 단계">
          <ol className="steps">
            {STEPS.map((label, i) => (
              <li key={label} aria-current={i + 1 === step ? 'step' : undefined}>
                <b>{i + 1}</b>
                {label}
              </li>
            ))}
          </ol>
        </nav>
        <div className="flow-meta">
          <TaskNote />
          {meta}
          <a className="btn" href={to('upload')}>
            나가기
          </a>
        </div>
      </div>
    </header>
  )
}

export function PageTitle({ title, lead, className = '' }: { title: string; lead?: string; className?: string }) {
  return (
    <div className={`stack-sm ${className}`}>
      <h1 className="page-title" tabIndex={-1}>{title}</h1>
      {lead && <p className="lead">{lead}</p>}
    </div>
  )
}

// A reserved slot for something wired later; `task` is the board task that fills it
export function Placeholder({ label, task, className = '', dark = false }: { label: string; task: string; className?: string; dark?: boolean }) {
  return (
    <div className={`placeholder${dark ? ' dark' : ''} ${className}`} role="img" aria-label={`${label} 자리 (${task})`}>
      {label} ({task}에서 연결)
    </div>
  )
}

// `label` names what the value is for screen readers (e.g. 역량: 문제 해결) so the visible chip needs no prefix
export const Chip = ({ kind = '', label, children }: { kind?: 'primary' | 'ok' | 'warn' | 'err' | ''; label?: string; children: ReactNode }) => (
  <span className={`chip ${kind}`}>
    {label && <span className="sr-only">{label}: </span>}
    {children}
  </span>
)

// Names the task that still has to fill this screen (F0-10, src/tasks.ts); also the way to the error-state gallery
export function TaskNote() {
  const route = useRoute()
  const task = SCREEN_TASKS[route || 'upload']
  if (!task) return null
  return (
    <aside className="task-note" aria-label="화면 구현 상태">
      <span>남은 구현 · {task}</span>
      <a href={to('errors')}>예외 상태 보기</a>
    </aside>
  )
}
