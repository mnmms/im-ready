import type { ReactNode } from 'react'
import { Chip, FlowHeader } from './Layout'

// Header shared by the preparation steps (환경 체크 → 문장 읽기 → 정면 맞추기 → 면접 준비 중)
// TODO(F1-5): persona and question count come from the setup choices
export function PrepHeader() {
  return (
    <FlowHeader
      step={2}
      meta={
        <>
          <Chip>친절한 관리자</Chip>
          <Chip kind="primary">질문 5개</Chip>
        </>
      }
    />
  )
}

// Level bars; `on` animates them while a check is running
export function Meter({ on, label }: { on: boolean; label: string }) {
  return (
    <div className={`meter${on ? ' on' : ''}`} role="img" aria-label={label}>
      {Array.from({ length: 16 }, (_, i) => (
        <i key={i} />
      ))}
    </div>
  )
}

// A dialog over the dimmed environment check; the dialog's own <h1> is the page heading
export function PrepDialog({ children }: { children: ReactNode }) {
  return (
    <div className="modal-host">
      <div className="screen" inert aria-hidden="true">
        <PrepHeader />
        <div className="container narrow wide">
          <p className="page-title">환경 체크</p>
          <section className="card">
            <div className="placeholder dark video">카메라 미리보기</div>
          </section>
        </div>
      </div>
      <main className="overlay">{children}</main>
    </div>
  )
}
