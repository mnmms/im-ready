import { expect, test } from 'vitest'
import { baseline, features, isAway, summarize, THRESHOLDS, type Frame } from './features'

// A frame as features() returns it; eye scores and angles relative to a person who sits a bit low (pitch -5°)
// with eyes leaning left (0.3), like the F10-1 recordings
const frame = (t: number, over: Partial<Frame> = {}): Frame => ({
  t, face: true, pose: true, yaw: 1, pitch: -5, eyeL: 0.3, eyeR: 0.02, eyeU: 0.05, eyeD: 0.1, blink: 0.05, tilt: 1, ...over,
})
const facing = (from: number, to: number, step = 100) => Array.from({ length: (to - from) / step }, (_, i) => frame(from + i * step))
const base = baseline(facing(0, 3000))!

test('features reads head angles, eye and blink scores from the face, and shoulder tilt from the pose', () => {
  const identity = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]
  const cats = [
    { categoryName: 'eyeLookOutLeft', score: 0.6 }, { categoryName: 'eyeLookInRight', score: 0.4 },
    { categoryName: 'eyeBlinkLeft', score: 0.8 }, { categoryName: 'eyeBlinkRight', score: 0.6 },
  ]
  const shoulders = [...Array(11).fill({ x: 0, y: 0 }), { x: 0.6, y: 0.5, visibility: 0.9 }, { x: 0.4, y: 0.5, visibility: 0.9 }]
  const f = features({ facialTransformationMatrixes: [{ data: identity }], faceBlendshapes: [{ categories: cats }] }, { landmarks: [shoulders] }, 640, 480, 7)
  expect(f).toMatchObject({ t: 7, face: true, pose: true, yaw: 0, pitch: 0, eyeL: 0.5, eyeR: 0, blink: 0.7, tilt: 0 })
})

test('features marks a frame without a face or with hidden shoulders', () => {
  const hidden = [...Array(11).fill({ x: 0, y: 0 }), { x: 0.6, y: 0.5, visibility: 0.2 }, { x: 0.4, y: 0.5, visibility: 0.9 }]
  expect(features(null, { landmarks: [hidden] }, 640, 480, 0)).toEqual({ t: 0, face: false, pose: false })
})

test('away is measured from the person\'s own baseline: their usual pitch and eye lean are facing', () => {
  expect(isAway(frame(0), base)).toBe(false)
  expect(isAway(frame(0, { pitch: -5 + THRESHOLDS.pitch + 1 }), base)).toBe(true) // looked down
  expect(isAway(frame(0, { eyeR: 0.02 + THRESHOLDS.eye + 0.05 }), base)).toBe(true) // eyes only
  expect(isAway(frame(0, { face: false }), base)).toBe(true)
})

test('a blink is not looking down: the eye check skips blink frames, the head check still applies', () => {
  expect(isAway(frame(0, { eyeD: 0.7, blink: 0.9 }), base)).toBe(false)
  expect(isAway(frame(0, { eyeD: 0.7, blink: 0.9, pitch: 20 }), base)).toBe(true)
})

test('summary counts only away runs of 1.5 s or more and has the API.md vision shape', () => {
  const frames = [
    ...facing(0, 2000),
    ...Array.from({ length: 5 }, (_, i) => frame(2000 + i * 100, { pitch: 20 })), // 0.5 s glance: not counted
    ...facing(2500, 4000),
    ...Array.from({ length: 20 }, (_, i) => frame(4000 + i * 100, { yaw: 60 })), // 2 s turned away: counted
    ...facing(6000, 8000),
  ]
  const s = summarize(frames, base)!
  expect(s.gaze.away_count).toBe(1)
  expect(s.gaze.front_ratio).toBeCloseTo((frames.length - 25) / frames.length, 2)
  expect(s).toMatchObject({ posture: { shoulder_tilt_deg: 1 }, face_ratio: 1, seconds: 7.9, module: 'v1' })
})

test('summary without a baseline uses the answer itself; without frames there is no summary', () => {
  expect(summarize(facing(0, 1000), null)?.gaze.front_ratio).toBe(1)
  expect(summarize([], base)).toBeNull()
  expect(summarize(facing(0, 1000).map((f) => ({ ...f, pose: false })), base)?.posture).toBeNull()
})
