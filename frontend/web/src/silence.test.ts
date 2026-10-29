import { afterEach, beforeEach, expect, test, vi } from 'vitest'
import { watchVoice } from './silence'

let level = 0 // sample amplitude the fake microphone returns

class FakeAudioContext {
  createAnalyser() {
    return {
      fftSize: 8,
      getFloatTimeDomainData: (a: Float32Array) => a.fill(level),
    }
  }
  createMediaStreamSource() {
    return { connect() {} }
  }
  close() {
    return Promise.resolve()
  }
}

beforeEach(() => {
  vi.useFakeTimers()
  vi.stubGlobal('AudioContext', FakeAudioContext)
  level = 0
})
afterEach(() => {
  vi.useRealTimers()
  vi.unstubAllGlobals()
})

test('never spoke: reports silence after 10s with heardVoice=false', () => {
  const onSilence = vi.fn()
  watchVoice({} as MediaStream, 10_000, onSilence)
  vi.advanceTimersByTime(9_000)
  expect(onSilence).not.toHaveBeenCalled()
  vi.advanceTimersByTime(1_200)
  expect(onSilence).toHaveBeenCalledExactlyOnceWith(false)
})

test('spoke then went quiet: 10s counts from the last voice, heardVoice=true', () => {
  const onSilence = vi.fn()
  watchVoice({} as MediaStream, 10_000, onSilence)
  level = 0.3
  vi.advanceTimersByTime(3_000)
  level = 0
  vi.advanceTimersByTime(9_000)
  expect(onSilence).not.toHaveBeenCalled()
  vi.advanceTimersByTime(1_500)
  expect(onSilence).toHaveBeenCalledExactlyOnceWith(true)
})

test('the stop function cancels the watch', () => {
  const onSilence = vi.fn()
  watchVoice({} as MediaStream, 10_000, onSilence)()
  vi.advanceTimersByTime(20_000)
  expect(onSilence).not.toHaveBeenCalled()
})
