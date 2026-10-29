import { useEffect, useRef, type CSSProperties, type ReactNode } from 'react'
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

const BARS = 32
const WAVE_H = 64

// Live bars for the mic checks (a MediaStream) and the speaker check (the playing clip): one look for both
export function Waveform({ source, label }: { source: MediaStream | HTMLAudioElement | null; label: string }) {
  const ref = useRef<HTMLCanvasElement>(null)
  useEffect(() => {
    const canvas = ref.current
    if (!canvas || typeof AudioContext === 'undefined') return
    const g = canvas.getContext('2d')
    if (!g) return
    canvas.width = canvas.clientWidth
    canvas.height = WAVE_H
    g.fillStyle = getComputedStyle(document.documentElement).getPropertyValue('--color-primary').trim() || '#3182f6'
    const slot = canvas.width / BARS
    const draw = (data: Uint8Array | null) => {
      g.clearRect(0, 0, canvas.width, WAVE_H)
      for (let i = 0; i < BARS; i++) {
        const h = Math.max(4, data ? (data[i] / 255) * WAVE_H : 0)
        g.beginPath()
        g.roundRect(i * slot + slot * 0.2, (WAVE_H - h) / 2, slot * 0.6, h, 2)
        g.fill()
      }
    }
    draw(null)
    if (!source) return
    const ctx = new AudioContext()
    const analyser = ctx.createAnalyser()
    analyser.fftSize = 128 // 64 bins, the lower BARS of them (about 0-6 kHz) cover speech
    const isClip = source instanceof HTMLAudioElement
    const node = isClip ? ctx.createMediaElementSource(source) : ctx.createMediaStreamSource(source)
    node.connect(analyser)
    if (isClip) analyser.connect(ctx.destination) // the mic stream must not reach the speakers
    const data = new Uint8Array(analyser.frequencyBinCount)
    let raf = 0
    const loop = () => {
      analyser.getByteFrequencyData(data)
      draw(data)
      raf = requestAnimationFrame(loop)
    }
    loop()
    return () => {
      cancelAnimationFrame(raf)
      void ctx.close()
      draw(null)
    }
  }, [source])
  return <canvas ref={ref} className="waveform" role="img" aria-label={label} />
}
