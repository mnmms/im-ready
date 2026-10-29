import { useEffect, useRef, useSyncExternalStore } from 'react'

// The webcam shared by the screens that show it (environment check, face guide, my face on the interview screen) and
// by the gaze/posture observer (F10-2). The video never leaves the browser (PRD 6번); only the summary is uploaded.

export type CameraStatus = 'off' | 'asking' | 'on' | 'denied'

interface State {
  status: CameraStatus
  stream: MediaStream | null
}

let state: State = { status: 'off', stream: null }
const listeners = new Set<() => void>()

function set(next: State) {
  state = next
  listeners.forEach((l) => l())
}

const subscribe = (l: () => void) => {
  listeners.add(l)
  return () => listeners.delete(l)
}

export const useCamera = () => useSyncExternalStore(subscribe, () => state)

// A stream with a live video track (test doubles and audio-only streams have none)
export const hasVideo = (s: MediaStream | null): s is MediaStream => !!s?.getVideoTracks?.().some((t) => t.readyState === 'live')
export const getCamera = () => state

export const CAMERA_DENIED_GUIDE = '카메라를 쓸 수 없어요. 카메라 없이도 면접은 진행돼요 (시선·자세 관찰만 빠져요). 쓰려면 주소창 왼쪽 자물쇠 아이콘 → 카메라 → 허용을 누른 뒤 새로고침해 주세요.'

// Opens the camera once; later calls reuse it. A refusal is remembered so the screens stop asking (the browser would
// not show the prompt again anyway)
export async function openCamera(): Promise<MediaStream | null> {
  if (state.status === 'on' || state.status === 'denied') return state.stream
  if (state.status === 'asking') return null
  set({ status: 'asking', stream: null })
  try {
    const stream = await navigator.mediaDevices.getUserMedia({ video: { width: 640, height: 480 } })
    set({ status: 'on', stream })
    return stream
  } catch {
    set({ status: 'denied', stream: null })
    return null
  }
}

// Turns the camera light off when the interview ends; the next interview screen opens it again
export function closeCamera() {
  state.stream?.getTracks().forEach((t) => t.stop())
  set({ status: state.status === 'denied' ? 'denied' : 'off', stream: null })
}

// Tests start from a closed camera
export function resetCamera() {
  state.stream?.getTracks().forEach((t) => t.stop())
  set({ status: 'off', stream: null })
}

// Opens the camera when the screen shows and keeps a <video> on its stream
export function useCameraVideo() {
  const camera = useCamera()
  const ref = useRef<HTMLVideoElement>(null)
  useEffect(() => {
    void openCamera()
  }, [])
  useEffect(() => {
    const v = ref.current
    if (!v || !hasVideo(camera.stream)) return
    v.srcObject = camera.stream
    void v.play().catch(() => {})
  }, [camera.stream])
  return { ref, status: camera.status }
}
