import type { VisionSummary } from './features'

// Numbers and a one-line guide from the vision summary, for the feedback dialog and the report (F10-3). Not a score
// and never added to the BARS score (PRD 6번). The bands are [proposed]: in the F10-1 recordings people answering
// while facing the screen stayed at 0.62-0.93 front ratio, and a shoulder tilt over 3° separated slouching.

export const GAZE_GOOD = 0.8
export const GAZE_LOW = 0.6
const FACE_MIN = 0.6 // below this the camera mostly missed the face, so gaze numbers say little
// F10-1: shoulder tilt over this separated "sitting tilted" from sitting straight (accuracy 0.95)
export const TILT_DEG = 3
// [proposed] v2 (vision-baseline README 6번, analyze.py on the 4 recordings): over the answer, the head tilt median
// (sitting straight up to 6.7° when looking aside, sitting tilted from 4.9°) and the share of tilted frames
// (sitting straight up to 0.28, sitting tilted from 0.94); a tip when either is past its cut
export const HEAD_DEG = 4.5
export const TILTED_SHARE = 0.6

export interface VisionView {
  gaze: string // e.g. "정면 응시 82% · 시선 이탈 1회"
  posture: string // e.g. "어깨 수평 기울기 2.1° · 머리 기울기 1.4° · 기운 시간 12%"
  tip: string
}

type Posture = NonNullable<VisionSummary['posture']>

function postureLine(p: Posture, prefix = '') {
  const parts = [`어깨 수평 기울기 ${prefix}${p.shoulder_tilt_deg}°`]
  if (p.head_tilt_deg !== null && p.head_tilt_deg !== undefined) parts.push(`머리 기울기 ${prefix}${p.head_tilt_deg}°`)
  if (p.tilted_ratio !== undefined) parts.push(`기운 시간 ${prefix}${pct(p.tilted_ratio)}`)
  return parts.join(' · ')
}

// one posture tip, the plainest cause first
function postureTip(p: Posture): string | null {
  if (p.shoulder_tilt_deg > TILT_DEG) return '어깨선이 한쪽으로 기울었어요. 등을 펴고 양쪽 어깨 높이를 맞춰 앉아 보세요.'
  if ((p.head_tilt_deg ?? 0) > HEAD_DEG) return '머리가 한쪽 어깨 쪽으로 기울어 있었어요. 머리를 바로 세우고 답해 보세요.'
  if ((p.tilted_ratio ?? 0) > TILTED_SHARE) return `답변 시간의 ${pct(p.tilted_ratio)} 동안 자세가 기울어 있었어요. 끝까지 바른 자세를 유지해 보세요.`
  return null
}

// toFixed first: 0.725 * 100 is 72.49999…, which would round down
const pct = (r: number) => `${Math.round(Number((r * 100).toFixed(6)))}%`

export function visionView(v: VisionSummary | null | undefined): VisionView {
  if (!v) return { gaze: '보지 않음', posture: '보지 않음', tip: '카메라가 꺼져 있어 시선·자세는 보지 않았어요.' }
  const gaze = `정면 응시 ${pct(v.gaze.front_ratio)} · 시선 이탈 ${v.gaze.away_count}회`
  const posture = v.posture ? postureLine(v.posture) : '어깨가 보이지 않음'
  if (v.face_ratio < FACE_MIN) return { gaze, posture, tip: '얼굴이 화면에 잘 잡히지 않았어요. 카메라 위치를 맞추고 다시 해 보세요.' }
  const tips = [
    v.gaze.front_ratio >= GAZE_GOOD
      ? '화면 속 면접관을 잘 보며 말했어요.'
      : v.gaze.front_ratio >= GAZE_LOW
        ? '가끔 시선이 화면 밖으로 갔어요. 답을 떠올릴 때도 화면 쪽을 보면 좋아요.'
        : '시선이 자주 화면 밖으로 갔어요. 메모나 위쪽 대신 화면 속 면접관을 보며 말해 보세요.',
  ]
  const pTip = v.posture ? postureTip(v.posture) : null
  if (pTip) tips.push(pTip)
  return { gaze, posture, tip: tips.join(' ') }
}

// One line for several answers (the real-mode report): averages, and the answer that looked away most
export function visionOverall(byQuestion: (VisionSummary | null)[]): VisionView & { worst: number | null } {
  const seen = byQuestion.map((v, i) => ({ v, i })).filter((x): x is { v: VisionSummary; i: number } => !!x.v)
  if (!seen.length) return { ...visionView(null), worst: null }
  const front = seen.reduce((s, x) => s + x.v.gaze.front_ratio, 0) / seen.length
  const away = seen.reduce((s, x) => s + x.v.gaze.away_count, 0)
  // posture: the worst answer on each value
  const postures = seen.map((x) => x.v.posture).filter((p): p is Posture => !!p)
  const heads = postures.map((p) => p.head_tilt_deg).filter((h): h is number => typeof h === 'number')
  const posture: Posture | null = postures.length
    ? {
        shoulder_tilt_deg: Math.max(...postures.map((p) => p.shoulder_tilt_deg)),
        head_tilt_deg: heads.length ? Math.max(...heads) : null,
        tilted_ratio: Math.max(...postures.map((p) => p.tilted_ratio ?? 0)),
      }
    : null
  const worst = seen.reduce((a, b) => (b.v.gaze.front_ratio < a.v.gaze.front_ratio ? b : a))
  const summary: VisionSummary = {
    gaze: { front_ratio: front, away_count: away },
    posture,
    face_ratio: Math.min(...seen.map((x) => x.v.face_ratio)),
    seconds: seen.reduce((s, x) => s + x.v.seconds, 0),
    module: seen[0].v.module,
  }
  const view = visionView(summary)
  return {
    gaze: `정면 응시 평균 ${pct(front)} · 시선 이탈 ${away}회`,
    posture: posture ? postureLine(posture, '최대 ') : view.posture,
    tip: front < GAZE_GOOD && seen.length > 1 ? `질문 ${worst.i + 1}에서 시선이 가장 많이 벗어났어요. ${view.tip}` : view.tip,
    worst: worst.i,
  }
}
