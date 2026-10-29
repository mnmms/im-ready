const VOICE_RMS = 0.01 // measured on one PC (26.10.28): quiet room 0.001-0.006, normal voice about 0.022; shortcut: fixed value, tune with other mics
const POLL_MS = 200

// Calls onSilence once after `silenceMs` without voice (counted from the start). Returns a stop function.
export function watchVoice(stream: MediaStream, silenceMs: number, onSilence: (heardVoice: boolean) => void): () => void {
  // shortcut: without Web Audio there is no silence stop, only the stop button and the time limit
  if (typeof AudioContext === 'undefined') return () => {}

  const ctx = new AudioContext()
  const analyser = ctx.createAnalyser()
  ctx.createMediaStreamSource(stream).connect(analyser)
  const samples = new Float32Array(analyser.fftSize)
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
    if (rms > VOICE_RMS) {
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
  const id = window.setInterval(() => {
    analyser.getFloatTimeDomainData(samples)
    const rms = Math.sqrt(samples.reduce((sum, v) => sum + v * v, 0) / samples.length)
    onLevel(rms, rms > VOICE_RMS)
  }, POLL_MS)
  let stopped = false
  return () => {
    if (stopped) return
    stopped = true
    window.clearInterval(id)
    void ctx.close()
  }
}
