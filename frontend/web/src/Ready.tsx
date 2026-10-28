import { useEffect, useRef, useState } from 'react'
import type { CreateSessionInput, SessionCreated } from './api/types'
import { watchLevel } from './silence'

const JOB_LABELS = { ai_engineer: 'AI 엔지니어', data_scientist: '데이터 사이언티스트' }
const MODE_LABELS = { practice: '연습용', real: '실전용' }
const PERSONA_LABELS = { friendly: '친절한 관리자', strict: '엄격한 관리자' }

const PHASES = ['들이쉬기', '멈추기', '내쉬기']
const PHASE_SCALE = [1, 1, 0.62] // breathing circle size per phase, from the canvas
const PHASE_SEC = 4
const ROUNDS = 3
const BREATH_TOTAL = PHASE_SEC * PHASES.length * ROUNDS
const MIC_MAX_MS = 10000
const MIC_END_SILENCE_MS = 1500 // the test sentence is read once this long has passed since the last voice
// RMS that fills the level meter; normal voice measured about 0.022 (F2-3)
const METER_MAX = 0.05
// shortcut: midway between VOICE_RMS 0.01 and normal voice 0.022 on one PC (F2-3), tune with other mics
const QUIET_RMS = 0.015

interface Props {
  input: CreateSessionInput
  session: SessionCreated | null // null while POST /sessions is still running
  error: string
  onRetry: () => void
  onBack: () => void
  onStart: () => void
}

// Ready routine (canvas 3): breathing, mic check, camera slot. The session is created in the background meanwhile.
export default function Ready({ input, session, error, onRetry, onBack, onStart }: Props) {
  const [tick, setTick] = useState(0)
  const [breathing, setBreathing] = useState(true)
  const [mic, setMic] = useState<'idle' | 'testing' | 'good' | 'quiet' | 'silent' | 'denied'>('idle')
  const [level, setLevel] = useState(0)
  const stopMic = useRef<() => void>(() => {})

  const breathDone = tick >= BREATH_TOTAL
  useEffect(() => {
    if (!breathing || breathDone) return
    const id = window.setInterval(() => setTick((t) => t + 1), 1000)
    return () => window.clearInterval(id)
  }, [breathing, breathDone])

  useEffect(() => () => stopMic.current(), [])

  async function testMic() {
    stopMic.current()
    let stream: MediaStream
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: true })
    } catch {
      setMic('denied')
      return
    }
    const voiced: number[] = []
    let lastVoice = 0
    setMic('testing')
    const stopLevel = watchLevel(stream, (rms, voice) => {
      setLevel(Math.min(rms, METER_MAX))
      if (voice) {
        voiced.push(rms)
        lastVoice = Date.now()
      } else if (lastVoice && Date.now() - lastVoice >= MIC_END_SILENCE_MS) {
        finish()
      }
    })
    const timer = window.setTimeout(() => finish(), MIC_MAX_MS)
    function finish() {
      window.clearTimeout(timer)
      stopLevel()
      stream.getTracks().forEach((t) => t.stop())
      stopMic.current = () => {}
      setLevel(0)
      const mean = voiced.reduce((a, b) => a + b, 0) / (voiced.length || 1)
      setMic(voiced.length === 0 ? 'silent' : mean < QUIET_RMS ? 'quiet' : 'good')
    }
    stopMic.current = finish
  }

  function start() {
    stopMic.current()
    onStart()
  }

  const phaseIndex = Math.floor(tick / PHASE_SEC) % PHASES.length
  const phase = PHASES[phaseIndex]
  const count = PHASE_SEC - (tick % PHASE_SEC)
  const round = Math.min(Math.floor(tick / (PHASE_SEC * PHASES.length)) + 1, ROUNDS)
  const startLabel = session ? '준비됐어요, 면접 시작' : '질문 만드는 중…'

  return (
    <>
      <ul className="chips" aria-label="면접 설정">
        <li>{MODE_LABELS[input.mode]}</li>
        <li>{JOB_LABELS[input.job]}</li>
        <li>{PERSONA_LABELS[input.persona]}</li>
        <li>예상 질문 5개</li>
      </ul>
      <h1>시작하기 전에, 잠깐 숨 고르기</h1>
      <p className="sub">카메라와 마이크를 확인하고 1분만 호흡을 정리해요. 준비가 되면 언제든 바로 시작할 수 있어요.</p>

      <div className="ready">
        <section className="card camera" aria-labelledby="camera-title">
          <h2 id="camera-title">카메라</h2>
          {/* shortcut: placeholder only, the camera preview and face guide come with F10 (vision) */}
          <div className="camera-slot">카메라 미리보기는 준비 중이에요</div>
        </section>

        <div>
          <section className="card" aria-labelledby="breath-title">
            <h2 id="breath-title">1. 호흡 고르기</h2>
            {breathDone ? (
              <p role="status">호흡을 마쳤어요.</p>
            ) : (
              <div className="breath">
                <div className="breath-circle" style={{ transform: `scale(${tick === 0 ? 0.62 : PHASE_SCALE[phaseIndex]})` }} aria-hidden="true">
                  <span className="breath-count">{count}</span>
                </div>
                <div aria-live="polite">
                  <strong>{phase}</strong>
                  <p>
                    {round}/{ROUNDS}회
                  </p>
                </div>
              </div>
            )}
            <p className="sub">4초 들이쉬고 · 4초 멈추고 · 4초 내쉬기</p>
            {!breathDone && (
              <button type="button" className="btn-secondary" onClick={() => setBreathing((b) => !b)}>
                {breathing ? '호흡 안내 일시정지' : '호흡 안내 재생'}
              </button>
            )}
          </section>

          <section className="card" aria-labelledby="mic-title">
            <h2 id="mic-title">2. 마이크 테스트</h2>
            <p>아래 문장을 소리 내어 읽어보세요. “안녕하세요, 오늘 면접 잘 부탁드립니다.”</p>
            <label className="field">
              크기
              <meter min={0} max={METER_MAX} value={level} />
            </label>
            {mic === 'testing' && <p role="status">듣고 있어요. 문장을 끝까지 읽어 주세요.</p>}
            {mic === 'good' && <p role="status">목소리가 잘 들려요. 이 크기로 답변하면 좋아요.</p>}
            {mic === 'quiet' && <p role="status">목소리가 조금 작아요. 조금 더 크게 말하거나 마이크에 가까이 앉아 주세요.</p>}
            {mic === 'silent' && (
              <p role="alert" className="error">
                목소리가 들리지 않았어요. 마이크 가까이에서 다시 해 보세요.
              </p>
            )}
            {mic === 'denied' && (
              <p role="alert" className="error">
                마이크를 쓸 수 없어요. 브라우저 주소창 왼쪽 자물쇠 아이콘 → 마이크 → 허용을 누른 뒤 새로고침해 주세요.
              </p>
            )}
            <button type="button" className="btn-secondary" onClick={testMic} disabled={mic === 'testing'}>
              {mic === 'testing' ? '듣는 중…' : mic === 'idle' ? '마이크 테스트' : '다시 테스트'}
            </button>
          </section>
        </div>
      </div>

      {error ? (
        <>
          <p role="alert" className="error">
            {error}
          </p>
          <div className="actions">
            <button type="button" className="btn-primary" onClick={onRetry}>
              다시 시도
            </button>
            <button type="button" className="btn-secondary" onClick={onBack}>
              설정으로 돌아가기
            </button>
          </div>
        </>
      ) : (
        <>
          <div className="actions">
            <button type="button" className="btn-primary" onClick={start} disabled={!session}>
              {startLabel}
            </button>
            {!breathDone && (
              <button type="button" className="btn-secondary" onClick={start} disabled={!session}>
                루틴 건너뛰고 바로 시작
              </button>
            )}
            <button type="button" className="btn-secondary" onClick={onBack}>
              나가기
            </button>
          </div>
          {!session && <p role="status">이력서와 공고를 분석해 질문을 만들고 있어요. 10초 넘게 걸릴 수 있어요.</p>}
        </>
      )}
    </>
  )
}
