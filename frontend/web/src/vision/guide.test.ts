import { expect, test } from 'vitest'
import type { VisionSummary } from './features'
import { visionOverall, visionView } from './guide'

type Posture = NonNullable<VisionSummary['posture']>
const v = (front: number, away = 0, tilt: number | null = 1.2, face = 1, more: Partial<Posture> = {}): VisionSummary => ({
  gaze: { front_ratio: front, away_count: away },
  posture: tilt === null ? null : { shoulder_tilt_deg: tilt, head_tilt_deg: 1, tilted_ratio: 0.1, ...more },
  face_ratio: face,
  seconds: 30,
  module: 'v2',
})

test('without a camera the gaze and posture were not looked at', () => {
  expect(visionView(null)).toEqual({ gaze: '보지 않음', posture: '보지 않음', tip: '카메라가 꺼져 있어 시선·자세는 보지 않았어요.' })
})

test('a ratio on a half percent rounds up like people expect (72.5% -> 73%)', () => {
  expect(visionOverall([v(0.9), v(0.5), v(0.7), v(0.8)]).gaze).toBe('정면 응시 평균 73% · 시선 이탈 0회')
})

test('numbers are shown as they are, and the guide follows the front ratio band', () => {
  expect(visionView(v(0.86, 1))).toMatchObject({
    gaze: '정면 응시 86% · 시선 이탈 1회',
    posture: '어깨 수평 기울기 1.2° · 머리 기울기 1° · 기운 시간 10%',
    tip: '화면 속 면접관을 잘 보며 말했어요.',
  })
  expect(visionView(v(0.7)).tip).toContain('가끔 시선이 화면 밖으로')
  expect(visionView(v(0.4, 5)).tip).toContain('자주 화면 밖으로')
})

test('a tilted posture adds one line: the shoulder median, then the tilted share; hidden shoulders say so', () => {
  expect(visionView(v(0.9, 0, 3)).tip).toContain('어깨선이 한쪽으로 기울었어요')
  expect(visionView(v(0.9, 0, 1, 1, { tilted_ratio: 0.65 })).tip).toContain('답변 시간의 65% 동안 몸이나 머리가 한쪽으로 기울어')
  expect(visionView(v(0.9, 0, 1, 1, { tilted_ratio: 0.5 })).tip).not.toContain('기울어')
  // looking aside tilts the head a little: a head tilt median alone gives no tip (README 6번, 8 recordings)
  expect(visionView(v(0.9, 0, 1, 1, { head_tilt_deg: 7, tilted_ratio: 0.3 })).tip).not.toContain('기울어')
  expect(visionView(v(0.9, 0, null)).posture).toBe('어깨가 보이지 않음')
})

test('when the camera mostly missed the face the guide asks to fix the camera, not the gaze', () => {
  expect(visionView(v(0.2, 0, 1, 0.3)).tip).toBe('얼굴이 화면에 잘 잡히지 않았어요. 카메라 위치를 맞추고 다시 해 보세요.')
})

test('the report line averages the answers and names the one that looked away most', () => {
  const all = visionOverall([v(0.9, 0, 1), null, v(0.5, 4, 2.4, 1, { head_tilt_deg: 3 }), v(0.7, 1, 0.8), v(0.9, 0, 1)])
  expect(all.gaze).toBe('정면 응시 평균 75% · 시선 이탈 5회')
  expect(all.posture).toBe('어깨 수평 기울기 최대 2.4° · 머리 기울기 최대 3° · 기운 시간 최대 10%')
  expect(all.worst).toBe(2)
  expect(all.tip).toMatch(/^질문 3에서 시선이 가장 많이 벗어났어요/)
  expect(visionOverall([null, null]).tip).toBe('카메라가 꺼져 있어 시선·자세는 보지 않았어요.')
})
