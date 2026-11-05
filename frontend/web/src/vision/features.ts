// Gaze and posture numbers per frame and the per-answer `vision` summary (F10-2, docs/API.md 3번 "vision 형식").
// The calculation and thresholds come from the F10-1 recordings (model-labs/vision-baseline/features.js, README 6번);
// change them there first, then here, and bump VISION_MODULE (versions: README 7번).

export const VISION_MODULE = 'v2'

// [proposed] F10-1: from the person's facing baseline, pitch 10° or an eye score +0.2 is looking away (yaw 40° is the
// search range end, so head turns are caught by the eyes first), and only runs of 1.5 s count as one away
export const THRESHOLDS = { yaw: 40, pitch: 10, eye: 0.2, blink: 0.5, awayMinMs: 1500 } as const
// [proposed] v2 (vision-baseline README 6번 "v2 자세 항목", 8 recordings with posture.html's head-only tilt): a frame's
// posture is tilted when the shoulder line is past 3° or the head leans to a shoulder (머리 기울기, head roll) past 8°.
// The head is measured from level (0°), not from the baseline, so a baseline taken with the head slightly on one
// side no longer makes sitting straight read as facing (11.04); the same recordings give
// the same thresholds. Changed inside v2 since v2 was not merged yet (docs/VERSIONS.md 4번 1)
export const POSTURE = { shoulder: 3, headFrame: 8 } as const

const DEG = 180 / Math.PI
const EYES = ['eyeL', 'eyeR', 'eyeU', 'eyeD'] as const

export interface Frame {
  t: number // ms
  face: boolean
  pose: boolean
  yaw?: number
  pitch?: number
  roll?: number // head leaning to a shoulder (머리 기울기 from level, v2)
  eyeL?: number
  eyeR?: number
  eyeU?: number
  eyeD?: number
  blink?: number
  tilt?: number
}

export interface Baseline {
  yaw: number
  pitch: number
  roll: number
  eyeL: number
  eyeR: number
  eyeU: number
  eyeD: number
}

export interface VisionSummary {
  gaze: { front_ratio: number; away_count: number }
  posture: { shoulder_tilt_deg: number; head_tilt_deg: number | null; tilted_ratio: number } | null
  face_ratio: number
  seconds: number
  module: string
}

// The slices of the MediaPipe results this module reads
interface Category {
  categoryName: string
  score: number
}
export interface FaceResult {
  facialTransformationMatrixes?: { data: ArrayLike<number> }[]
  faceBlendshapes?: { categories: Category[] }[]
}
export interface PoseResult {
  landmarks?: { x: number; y: number; visibility?: number }[][]
}

const score = (cats: Category[], name: string) => cats.find((c) => c.categoryName === name)?.score ?? 0
const round = (v: number, n: number) => Number(v.toFixed(n))

// Head angles from the face transformation matrix (column-major 4x4), eye direction and blink scores (0-1, both eyes
// averaged, named from the subject's point of view), shoulder line tilt from the pose
export function features(face: FaceResult | null, pose: PoseResult | null, w: number, h: number, t: number): Frame {
  const f: Frame = { t, face: false, pose: false }
  const m = face?.facialTransformationMatrixes?.[0]?.data
  const cats = face?.faceBlendshapes?.[0]?.categories
  if (m && cats) {
    const r = (i: number, j: number) => m[j * 4 + i]
    f.face = true
    f.yaw = round(Math.asin(Math.max(-1, Math.min(1, -r(2, 0)))) * DEG, 2)
    f.pitch = round(Math.atan2(r(2, 1), r(2, 2)) * DEG, 2)
    f.roll = round(Math.atan2(r(1, 0), r(0, 0)) * DEG, 2)
    f.eyeL = round((score(cats, 'eyeLookOutLeft') + score(cats, 'eyeLookInRight')) / 2, 3)
    f.eyeR = round((score(cats, 'eyeLookInLeft') + score(cats, 'eyeLookOutRight')) / 2, 3)
    f.eyeU = round((score(cats, 'eyeLookUpLeft') + score(cats, 'eyeLookUpRight')) / 2, 3)
    f.eyeD = round((score(cats, 'eyeLookDownLeft') + score(cats, 'eyeLookDownRight')) / 2, 3)
    f.blink = round((score(cats, 'eyeBlinkLeft') + score(cats, 'eyeBlinkRight')) / 2, 3)
  }
  const lm = pose?.landmarks?.[0]
  if (lm?.[11] && lm[12] && Math.min(lm[11].visibility ?? 1, lm[12].visibility ?? 1) > 0.5) {
    const lx = lm[11].x * w, ly = lm[11].y * h, rx = lm[12].x * w, ry = lm[12].y * h
    if (Math.hypot(lx - rx, ly - ry) > 1) {
      let tilt = Math.atan2(ly - ry, lx - rx) * DEG
      if (tilt > 90) tilt -= 180
      if (tilt < -90) tilt += 180
      f.pose = true
      f.tilt = round(tilt, 2)
    }
  }
  return f
}

function median(xs: number[]) {
  if (!xs.length) return 0
  const s = [...xs].sort((a, b) => a - b)
  return s[Math.floor(s.length / 2)]
}

// The person's own facing values (medians while they look at the screen): cameras sit at different heights and eye
// scores lean to one side per person, so looking away is measured from this, not from fixed angles
export function baseline(frames: Frame[]): Baseline | null {
  const faced = frames.filter((f) => f.face)
  if (!faced.length) return null
  const med = (k: keyof Baseline) => median(faced.map((f) => f[k] ?? 0))
  return { yaw: med('yaw'), pitch: med('pitch'), roll: med('roll'), eyeL: med('eyeL'), eyeR: med('eyeR'), eyeU: med('eyeU'), eyeD: med('eyeD') }
}

// How far a frame is from the baseline on each of the three checks; `eye` is null on a blink frame (skipped), and the
// whole result is null without a face. isAway() and the hidden check panel both read this, so they cannot disagree.
export function deviations(f: Frame, b: Baseline): { yaw: number; pitch: number; eye: number | null } | null {
  if (!f.face) return null
  return {
    yaw: Math.abs((f.yaw ?? 0) - b.yaw),
    pitch: Math.abs((f.pitch ?? 0) - b.pitch),
    // a closing eyelid also raises the down score, so blink frames skip the eye check
    eye: (f.blink ?? 0) > THRESHOLDS.blink ? null : Math.max(...EYES.map((k) => (f[k] ?? 0) - b[k])),
  }
}

// Away when the face is missing or any one of head yaw, head pitch or an eye score moved past its threshold
export function isAway(f: Frame, b: Baseline): boolean {
  const d = deviations(f, b)
  if (!d) return true
  return d.yaw > THRESHOLDS.yaw || d.pitch > THRESHOLDS.pitch || (d.eye !== null && d.eye > THRESHOLDS.eye)
}

// Posture of one frame (v2): shoulder line angle and the head's lean to a shoulder, both from level; null when the
// shoulders are not seen (head is null without a face). isTilted() and the check panel both read this.
export function postureOf(f: Frame): { shoulder: number; head: number | null } | null {
  if (!f.pose) return null
  return { shoulder: Math.abs(f.tilt ?? 0), head: f.face ? Math.abs(f.roll ?? 0) : null }
}

export function isTilted(f: Frame): boolean {
  const p = postureOf(f)
  return !!p && (p.shoulder > POSTURE.shoulder || (p.head !== null && p.head > POSTURE.headFrame))
}

// [proposed: 11.04] The face guide's live line is stricter on the head while the person faces the screen: 8° let a
// clear lean pass there. Sitting still and straight held the head within 1.7° in 90% of the recordings' frames. Looking
// away keeps 8°, as a turned head leans with it (look-side median 4.2°). Answers keep isTilted() (8°).
export const GUIDE_HEAD = 4
export function guideTilted(f: Frame, away: boolean): boolean {
  const head = postureOf(f)?.head ?? null
  return isTilted(f) || (!away && head !== null && head > GUIDE_HEAD)
}

// [proposed] The face guide must not take a tilted posture as the person's "facing" baseline: the gaze is measured
// from it (head turn, eye scores), and a head on one side skews those. Same per-frame limits, medians over the
// capture so a moment's movement does not fail it. In the 8 F10-1 recordings people sitting still and straight held
// the head at 0.5~1.3° and the shoulders at 0.3~1.9°.
export function baselineTilted(frames: Frame[]): boolean {
  const shoulders = frames.filter((f) => f.pose).map((f) => Math.abs(f.tilt ?? 0))
  const heads = frames.filter((f) => f.face).map((f) => Math.abs(f.roll ?? 0))
  return (shoulders.length > 0 && median(shoulders) > POSTURE.shoulder) || (heads.length > 0 && median(heads) > POSTURE.headFrame)
}

// One answer's summary (API.md 3번). Without a baseline from the face-guide step the answer's own frames stand in.
// null when the camera saw nothing.
export function summarize(frames: Frame[], base: Baseline | null): VisionSummary | null {
  if (!frames.length) return null
  const b = base ?? baseline(frames)
  const away = (f: Frame) => (b ? isAway(f, b) : true)
  let count = 0
  let runStart: number | null = null
  for (const f of frames) {
    if (away(f)) {
      if (runStart === null) runStart = f.t
    } else {
      if (runStart !== null && f.t - runStart >= THRESHOLDS.awayMinMs) count++
      runStart = null
    }
  }
  const last = frames[frames.length - 1]
  if (runStart !== null && last.t - runStart >= THRESHOLDS.awayMinMs) count++
  // v2: a lean held for part of an answer did not move the medians, so the share of tilted frames is added
  const posed = frames.filter((f) => f.pose)
  const heads = posed.filter((f) => f.face).map((f) => Math.abs(f.roll ?? 0))
  return {
    gaze: { front_ratio: round(frames.filter((f) => !away(f)).length / frames.length, 2), away_count: count },
    posture: posed.length
      ? {
          shoulder_tilt_deg: round(median(posed.map((f) => Math.abs(f.tilt ?? 0))), 1),
          head_tilt_deg: heads.length ? round(median(heads), 1) : null,
          tilted_ratio: round(posed.filter((f) => isTilted(f)).length / posed.length, 2),
        }
      : null,
    face_ratio: round(frames.filter((f) => f.face).length / frames.length, 2),
    seconds: round((last.t - frames[0].t) / 1000, 1),
    module: VISION_MODULE,
  }
}
