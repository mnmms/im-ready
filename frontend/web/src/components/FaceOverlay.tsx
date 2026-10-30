import { useEffect, useRef } from 'react'
import { useCamera } from '../vision/camera'
import { getVision, watchLive, type LiveFrame, type Point } from '../vision/observer'

// The face outline and shoulder line drawn over the face-guide camera (F10-3), so the person sees that the face is
// found and what the baseline step is doing: blue while the baseline is taken, then the outline green when facing the
// screen and orange when looking away, and the shoulder line green when sitting straight and purple when tilted. Drawn straight onto a canvas each frame; React only hears when facing/away changes.

export type FaceState = 'front' | 'away' | 'tilted' | 'none'

// looking away and sitting tilted get different colours so they can be told apart at a glance
const COLORS = { capture: '#2f6fed', front: '#16a34a', away: '#f59e0b', tilted: '#a855f7', idle: '#ffffff' }

export default function FaceOverlay({ onState }: { onState?: (s: FaceState) => void }) {
  const ref = useRef<HTMLCanvasElement>(null)
  const report = useRef(onState)
  useEffect(() => {
    report.current = onState
  })

  // re-attached when the camera comes on (or back), which also starts the frame loop
  const { stream } = useCamera()
  useEffect(() => {
    if (!stream) return
    let last: FaceState | null = null
    return watchLive((live: LiveFrame) => {
      const c = ref.current
      const ctx = c?.getContext('2d')
      if (!c || !ctx) return
      // the canvas covers the shown video, which is object-fit: cover; map video points the same way
      const w = c.clientWidth, h = c.clientHeight
      const dpr = window.devicePixelRatio || 1
      if (c.width !== Math.round(w * dpr) || c.height !== Math.round(h * dpr)) {
        c.width = Math.round(w * dpr)
        c.height = Math.round(h * dpr)
      }
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0)
      ctx.clearRect(0, 0, w, h)
      const scale = Math.max(w / live.width, h / live.height)
      const ox = (w - live.width * scale) / 2, oy = (h - live.height * scale) / 2
      const at = (p: Point) => [ox + p.x * live.width * scale, oy + p.y * live.height * scale] as const
      // one thing per mark: the face outline is the gaze, the shoulder line the posture; the gaze wins the one-line state
      const state: FaceState = !live.oval ? 'none' : live.away ? 'away' : live.tilted ? 'tilted' : 'front'
      const capturing = !!getVision().capture
      const tone = (bad: boolean | null, badColor: string) => (capturing ? COLORS.capture : bad === null ? COLORS.idle : bad ? badColor : COLORS.front)
      ctx.lineWidth = 3
      ctx.lineJoin = 'round'
      if (live.oval) {
        ctx.strokeStyle = tone(live.away, COLORS.away)
        ctx.beginPath()
        live.oval.forEach((p, i) => (i ? ctx.lineTo(...at(p)) : ctx.moveTo(...at(p))))
        ctx.closePath()
        ctx.stroke()
      }
      if (live.shoulders) {
        ctx.strokeStyle = tone(live.tilted, COLORS.tilted)
        ctx.beginPath()
        ctx.moveTo(...at(live.shoulders[0]))
        ctx.lineTo(...at(live.shoulders[1]))
        ctx.stroke()
      }
      if (state !== last) {
        last = state
        report.current?.(state)
      }
    })
  }, [stream])

  return <canvas ref={ref} className="face-overlay" aria-hidden="true" />
}
