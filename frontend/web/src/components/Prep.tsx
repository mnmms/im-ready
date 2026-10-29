import type { CSSProperties, ReactNode } from 'react'
import { useSession } from '../session'
import { Chip, FlowHeader } from './Layout'

const PERSONA_LABELS = { friendly: '친절한 관리자', strict: '엄격한 관리자' }
const MODE_LABELS = { practice: '연습용', real: '실전용' }

// Header shared by the preparation steps (환경 체크 → 문장 읽기 → 정면 맞추기 → 면접 준비 중)
export function PrepHeader() {
  const { draft } = useSession()
  return (
    <FlowHeader
      step={2}
      meta={
        <>
          <Chip>{MODE_LABELS[draft.mode]}</Chip>
          <Chip>{PERSONA_LABELS[draft.persona]}</Chip>
          <Chip kind="primary">질문 5개</Chip>
        </>
      }
    />
  )
}

// Level bars. With `level` (0-1) the bars follow the live input; with only `on` they animate.
export function Meter({ on, level, label }: { on: boolean; level?: number; label: string }) {
  const live = level !== undefined
  return (
    <div
      className={`meter${on ? ' on' : ''}${live ? ' live' : ''}`}
      role="img"
      aria-label={label}
      style={live ? ({ '--lv': level } as CSSProperties) : undefined}
    >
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
