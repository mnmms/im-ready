import { render } from '@testing-library/react'
import { afterEach, expect, test, vi } from 'vitest'
import type { LiveFrame } from '../vision/observer'
import FaceOverlay from './FaceOverlay'

// The outline and the shoulder line take their colours from the live frame (F10-3). The frame loop and the camera are
// replaced: the test hands frames to the overlay and records what it strokes.
let send: (f: LiveFrame) => void = () => {}
vi.mock('../vision/observer', () => ({
  watchLive: (cb: (f: LiveFrame) => void) => ((send = cb), () => {}),
  getVision: () => ({ capture: null }),
}))
vi.mock('../vision/camera', () => ({ useCamera: () => ({ stream: {} }) }))

const strokes: string[] = []
const ctx = {
  strokeStyle: '',
  setTransform() {}, clearRect() {}, beginPath() {}, moveTo() {}, lineTo() {}, closePath() {},
  stroke() {
    strokes.push(this.strokeStyle)
  },
}
vi.spyOn(HTMLCanvasElement.prototype, 'getContext').mockReturnValue(ctx as unknown as CanvasRenderingContext2D)
afterEach(() => {
  strokes.length = 0
})

const p = { x: 0.5, y: 0.5 }
const frame = (away: boolean, tilted: boolean): LiveFrame => ({
  frame: { t: 0, face: true, pose: true }, oval: [p, p, p], shoulders: [p, p], away, tilted, width: 640, height: 480,
})

test.each([
  ['facing, sitting straight', false, false, ['#16a34a', '#16a34a'], 'front'],
  ['looking away', true, false, ['#f59e0b', '#16a34a'], 'away'],
  ['facing but tilted: the outline turns purple like the line above the video', false, true, ['#a855f7', '#a855f7'], 'tilted'],
  ['looking away and tilted: the posture wins, as a tilted head also skews the gaze', true, true, ['#a855f7', '#a855f7'], 'tilted'],
])('%s', (_, away, tilted, colours, state) => {
  const onState = vi.fn()
  render(<FaceOverlay onState={onState} />)
  send(frame(away, tilted))
  expect(strokes).toEqual(colours) // [outline, shoulder line]
  expect(onState).toHaveBeenLastCalledWith(state)
})
