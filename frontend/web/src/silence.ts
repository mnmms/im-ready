const VOICE_RMS = 0.01 // measured on one PC (26.10.28): quiet room 0.001-0.006, normal voice about 0.022; shortcut: fixed value, tune with other mics
const POLL_MS = 200
const MIN_RUN = 2 // polls in a row (0.4 s) before a level counts as voice, so a flickering noise does not reset the 10 s silence
const MAX_VOICE_RMS = 0.02 // the adaptive threshold never goes above this, normal voice is about 0.022

// A mic with a noisy room or auto gain stays above the fixed VOICE_RMS even when nobody speaks, so the threshold follows
// the quietest level heard so far (twice that, between VOICE_RMS and MAX_VOICE_RMS)
function voiceDetector() {
  let floor = Infinity
  let run = 0 // consecutive polls above the threshold: speech lasts, ambient noise flickers
  return (rms: number) => {
    if (rms > 0.0005) floor = Math.min(floor, rms) // ignore the dead-silent start of the audio context
    const th = Math.min(MAX_VOICE_RMS, Math.max(VOICE_RMS, floor * 2))
    run = rms > th ? run + 1 : 0
    return run >= MIN_RUN
  }
}

// Calls onSilence once after `silenceMs` without voice (counted from the start). Returns a stop function.
export function watchVoice(stream: MediaStream, silenceMs: number, onSilence: (heardVoice: boolean) => void): () => void {
  // shortcut: without Web Audio there is no silence stop, only the stop button and the time limit
  if (typeof AudioContext === 'undefined') return () => {}

  const ctx = new AudioContext()
  const analyser = ctx.createAnalyser()
  ctx.createMediaStreamSource(stream).connect(analyser)
  const samples = new Float32Array(analyser.fftSize)
  const isVoice = voiceDetector()
  let heard = false
  let lastVoice = Date.now()
  let stopped = false

  // Safe to call twice: the silence stop and the recorder's onstop both call it
  const stop = () => {
    if (stopped) return
    stopped = true
    window.clearInterval(id)
    void ctx.close()
  }
  const id = window.setInterval(() => {
    analyser.getFloatTimeDomainData(samples)
    const rms = Math.sqrt(samples.reduce((sum, v) => sum + v * v, 0) / samples.length)
    if (isVoice(rms)) {
      heard = true
      lastVoice = Date.now()
    } else if (Date.now() - lastVoice >= silenceMs) {
      stop()
      onSilence(heard)
    }
  }, POLL_MS)
  return stop
}

// Reports the input level every POLL_MS for the mic test on the ready screen. Returns a stop function.
export function watchLevel(stream: MediaStream, onLevel: (rms: number, voice: boolean) => void): () => void {
  if (typeof AudioContext === 'undefined') return () => {}

  const ctx = new AudioContext()
  const analyser = ctx.createAnalyser()
  ctx.createMediaStreamSource(stream).connect(analyser)
  const samples = new Float32Array(analyser.fftSize)
  const isVoice = voiceDetector()
  const id = window.setInterval(() => {
    analyser.getFloatTimeDomainData(samples)
    const rms = Math.sqrt(samples.reduce((sum, v) => sum + v * v, 0) / samples.length)
    onLevel(rms, isVoice(rms))
  }, POLL_MS)
  let stopped = false
  return () => {
    if (stopped) return
    stopped = true
    window.clearInterval(id)
    void ctx.close()
  }
}
