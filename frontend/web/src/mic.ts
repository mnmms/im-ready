import { useEffect, useRef, useState } from 'react'
import { watchLevel } from './silence'

// Mic checks on the preparation steps (F1-5): a live level meter, and listening to one test sentence.

// RMS that fills the level meter; normal voice measured about 0.022 (F2-3)
export const METER_MAX = 0.03
// shortcut: midway between VOICE_RMS 0.01 and normal voice 0.022 on one PC (F2-3), tune with other mics
const QUIET_RMS = 0.015
const START_DELAY_MS = 1000 // the clock starts this long after the mic opens, so the reader has time to begin
const MIN_VOICED = 3 // polls with voice (about 0.6 s); a single click or knock is not speech
const END_SILENCE_MS = 1500 // the test sentence is read once this long has passed since the last voice

export type SentenceResult = 'listening' | 'good' | 'quiet' | 'silent' | 'denied'

export const DENIED_GUIDE = '마이크를 쓸 수 없어요. 브라우저 주소창 왼쪽 자물쇠 아이콘 → 마이크 → 허용을 누른 뒤 새로고침해 주세요.'

async function openMic(): Promise<MediaStream | null> {
  try {
    return await navigator.mediaDevices.getUserMedia({ audio: true })
  } catch {
    return null
  }
}

// Live input level (0-1 of METER_MAX) while `on`; `denied` when the browser blocks the mic
export function useMicLevel(on: boolean) {
  const [level, setLevel] = useState(0)
  const [denied, setDenied] = useState(false)
  const [stream, setStream] = useState<MediaStream | null>(null)
  useEffect(() => {
    if (!on) return
    let stop = () => {}
    let closed = false
    void openMic().then((stream) => {
      if (!stream) return setDenied(true)
      if (closed) return stream.getTracks().forEach((t) => t.stop())
      setDenied(false)
      setStream(stream)
      const stopLevel = watchLevel(stream, (rms) => setLevel(Math.min(rms, METER_MAX) / METER_MAX))
      stop = () => {
        stopLevel()
        stream.getTracks().forEach((t) => t.stop())
      }
    })
    return () => {
      closed = true
      stop()
      setLevel(0)
      setStream(null)
    }
  }, [on])
  return { level, denied, stream }
}

// Listens for one sentence for up to `maxMs`; ends early once the voice stops (F1-5 mic test)
export function useSentenceCheck(maxMs: number) {
  const [result, setResult] = useState<SentenceResult>('listening')
  const [level, setLevel] = useState(0)
  const [started, setStarted] = useState(false)
  const [stream, setStream] = useState<MediaStream | null>(null)
  const done = useRef(false)
  useEffect(() => {
    let stop = () => {}
    let closed = false
    void openMic().then((stream) => {
      if (closed) return stream?.getTracks().forEach((t) => t.stop())
      if (!stream) return setResult('denied')
      setStream(stream)
      const voiced: number[] = []
      let lastVoice = 0
      const finish = () => {
        if (done.current) return
        done.current = true
        stop()
        setLevel(0)
        const mean = voiced.reduce((a, b) => a + b, 0) / (voiced.length || 1)
        setResult(voiced.length < MIN_VOICED ? 'silent' : mean < QUIET_RMS ? 'quiet' : 'good')
      }
      const stopLevel = watchLevel(stream, (rms, voice) => {
        setLevel(Math.min(rms, METER_MAX) / METER_MAX)
        if (voice) {
          voiced.push(rms)
          lastVoice = Date.now()
        } else if (lastVoice && Date.now() - lastVoice >= END_SILENCE_MS) {
          finish()
        }
      })
      const begin = window.setTimeout(() => setStarted(true), START_DELAY_MS)
      const timer = window.setTimeout(finish, START_DELAY_MS + maxMs)
      stop = () => {
        window.clearTimeout(begin)
        window.clearTimeout(timer)
        stopLevel()
        stream.getTracks().forEach((t) => t.stop())
      }
    })
    return () => {
      closed = true
      stop()
    }
  }, [maxMs])
  return { result, level, started, stream }
}
