import { useRef } from 'react'
import { toggleVisionDebug } from './observer'

// 5 taps within 3 s open the hidden gaze/posture check panel (components/VisionDebug.tsx, F10-3)
const TAPS = 5
const TAP_WINDOW_MS = 3000

export function useSecretTaps(onOpen: () => void = toggleVisionDebug) {
  const taps = useRef<number[]>([])
  return () => {
    const now = Date.now()
    taps.current = [...taps.current.filter((t) => now - t < TAP_WINDOW_MS), now]
    if (taps.current.length >= TAPS) {
      taps.current = []
      onOpen()
    }
  }
}
