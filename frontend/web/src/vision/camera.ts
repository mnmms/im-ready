import { useEffect, useRef, useSyncExternalStore } from 'react'

// The webcam shared by the screens that show it (environment check, face guide, my face on the interview screen) and
// by the gaze/posture observer (F10-2). The video never leaves the browser (PRD 6번); only the summary is uploaded.
// 'denied': the browser refused; 'lost': it was on and then stopped (unplugged, taken by another app, permission
// turned off). Both can be turned back on without reloading, which would lose the interview kept in memory.

export type CameraStatus = 'off' | 'asking' | 'on' | 'denied' | 'lost'
// why the camera could not be opened: blocked in the browser (the prompt is not shown again, only the address bar can
// allow it), held by another app, or not there
export type CameraReason = 'blocked' | 'busy' | 'missing' | null

interface State {
  status: CameraStatus
  stream: MediaStream | null
  reason: CameraReason
  retryFailed: boolean // "카메라 다시 켜기" was pressed and it still did not open, so the screen says so
}

let state: State = { status: 'off', stream: null, reason: null, retryFailed: false }
const listeners = new Set<() => void>()

function set(next: Partial<State> & Pick<State, 'status' | 'stream'>) {
  state = { reason: null, retryFailed: false, ...next }
  listeners.forEach((l) => l())
}

// getUserMedia error names (Chrome's older names too)
function reasonOf(e: unknown): CameraReason {
  const name = (e as { name?: string })?.name
  if (name === 'NotReadableError' || name === 'TrackStartError' || name === 'AbortError') return 'busy'
  if (name === 'NotFoundError' || name === 'DevicesNotFoundError' || name === 'OverconstrainedError') return 'missing'
  return 'blocked'
}

// What the camera slot says when it is off, and after a retry that did not work
export function cameraOffText(s: Pick<State, 'status' | 'reason' | 'retryFailed'>): { title: string; hint: string | null } {
  const title =
    s.reason === 'busy' ? '다른 프로그램이 카메라를 쓰고 있어요'
    : s.reason === 'missing' ? '카메라를 찾지 못했어요'
    : s.status === 'lost' ? '카메라가 꺼졌어요'
    : '카메라가 차단돼 있어요'
  const hint = !s.retryFailed ? null
    : s.reason === 'busy' ? '다시 켜지 못했어요. 카메라를 쓰는 프로그램(화상회의 등)을 끄고 다시 눌러 주세요.'
    : s.reason === 'missing' ? '다시 켜지 못했어요. 카메라 연결을 확인하고 다시 눌러 주세요.'
    : '다시 켜지 못했어요. 브라우저가 카메라를 막고 있어요. 주소창 왼쪽 아이콘 → 카메라 → 허용으로 바꾸면 바로 켜져요.'
  return { title, hint }
}

const subscribe = (l: () => void) => {
  listeners.add(l)
  return () => listeners.delete(l)
}

export const useCamera = () => useSyncExternalStore(subscribe, () => state)
export const getCamera = () => state

// A stream with a live video track (test doubles and audio-only streams have none)
export const hasVideo = (s: MediaStream | null): s is MediaStream => !!s?.getVideoTracks?.().some((t) => t.readyState === 'live')

// the address-bar hint only helps when the browser blocked the camera, not when another app holds it or none is there
export const cameraDeniedGuide = (reason: CameraReason) =>
  '카메라를 쓸 수 없어요. 카메라 없이도 면접은 진행돼요 (시선·자세 관찰만 빠져요).' +
  (reason === 'blocked' ? ' 쓰려면 주소창 왼쪽 자물쇠 아이콘 → 카메라 → 허용을 눌러 주세요.' : '')
export const CAMERA_LOST_GUIDE = '카메라가 꺼졌어요. 면접은 그대로 진행돼요. 다시 켜면 다음 답변부터 시선·자세를 다시 봐요.'

// Bumped by every request and close, so a request answered after a close (or a newer request) stops its own stream
// instead of leaving a camera on that nothing holds (leaving the screen while asking, StrictMode's double mount)
let asked = 0

async function request(retry = false) {
  const id = ++asked
  set({ status: 'asking', stream: null })
  try {
    const stream = await navigator.mediaDevices.getUserMedia({ video: { width: 640, height: 480 } })
    if (id !== asked) {
      stream.getTracks().forEach((t) => t.stop())
      return state.stream
    }
    // the track ends when the camera goes away; the answer recorded meanwhile gets no vision (observer.ts)
    stream.getVideoTracks?.().forEach((t) =>
      t.addEventListener?.('ended', () => {
        if (state.stream === stream) set({ status: 'lost', stream: null })
      }),
    )
    set({ status: 'on', stream })
    return stream
  } catch (e) {
    if (id !== asked) return state.stream
    set({ status: 'denied', stream: null, reason: reasonOf(e), retryFailed: retry })
    return null
  }
}

// Opens the camera once; later calls reuse it. A refusal or a lost camera is not asked again on its own (the browser
// would not show the prompt again anyway): retryCamera() or the permission turning to "allow" does that.
export async function openCamera(): Promise<MediaStream | null> {
  if (state.status !== 'off') return state.stream
  return request()
}

// "카메라 다시 켜기"
export function retryCamera() {
  if (state.status === 'asking' || state.status === 'on') return
  void request(true)
}

// Turns the camera light off when the interview ends; the next interview screen opens it again
export function closeCamera() {
  asked++
  const s = state.stream
  set(state.status === 'denied' ? { ...state } : { status: 'off', stream: null })
  s?.getTracks().forEach((t) => t.stop())
}

// Tests start from a closed camera
export function resetCamera() {
  asked++
  const s = state.stream
  set({ status: 'off', stream: null })
  s?.getTracks().forEach((t) => t.stop())
}

// Turning the camera to "allow" in the address bar brings it back without a reload (Chrome reports the change)
let watching = false
function watchPermission() {
  if (watching) return
  watching = true
  navigator.permissions
    ?.query({ name: 'camera' as PermissionName })
    .then((p) => {
      p.addEventListener('change', () => {
        if (p.state === 'granted' && (state.status === 'denied' || state.status === 'lost')) retryCamera()
      })
    })
    .catch(() => {})
}

// Opens the camera when the screen shows and keeps a <video> on its stream
export function useCameraVideo() {
  const camera = useCamera()
  const ref = useRef<HTMLVideoElement>(null)
  useEffect(() => {
    watchPermission()
    void openCamera()
  }, [])
  useEffect(() => {
    const v = ref.current
    if (!v || !hasVideo(camera.stream)) return
    v.srcObject = camera.stream
    void Promise.resolve(v.play()).catch(() => {})
  }, [camera.stream])
  return { ref, status: camera.status, camera }
}
