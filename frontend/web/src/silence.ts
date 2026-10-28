const VOICE_RMS = 0.02 // shortcut: fixed loudness threshold, tune with real mics if it cuts people off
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

  const stop = () => {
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
