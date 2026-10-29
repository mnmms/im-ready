import { useEffect, useState } from 'react'
import { PrepDialog, Waveform } from '../components/Prep'
import { DENIED_GUIDE, useSentenceCheck } from '../mic'
import { to } from '../router'

const LIMIT_MS = 5000

export default function SpeakTest() {
  const { result, started, stream } = useSentenceCheck(LIMIT_MS)
  const [left, setLeft] = useState(LIMIT_MS / 1000)
  useEffect(() => {
    if (result !== 'listening' || !started) return
    const id = window.setInterval(() => setLeft((s) => Math.max(0, s - 1)), 1000)
    return () => window.clearInterval(id)
  }, [result, started])
  // No voice at all: the retry notice (canvas 3-C)
  useEffect(() => {
    if (result === 'silent') location.hash = to('prepare/retry')
  }, [result])

  return (
    <PrepDialog>
      <div className="dialog" role="dialog" aria-modal="true" aria-labelledby="sp-t">
        <svg className="icon-primary" width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
          <circle cx="12" cy="13" r="8" />
          <path d="M12 9v4l2.5 2M9.5 2.5h5" />
        </svg>
        <strong className="countdown" role="timer" aria-label={`남은 시간 ${left}초`}>
          00:{String(left).padStart(2, '0')}
        </strong>
        <h1 id="sp-t" tabIndex={-1}>
          아래 문장을 5초 안에 읽어주세요.
        </h1>
        <div className="inset">
          <strong>“저는 새로운 도전을 좋아하고, 팀과 함께 성장하는 것을 즐깁니다.”</strong>
        </div>
        <Waveform source={result === 'listening' ? stream : null} label="내 목소리 음량 표시" />
        {result === 'listening' && <p role="status">듣고 있어요. 문장을 끝까지 읽어 주세요.</p>}
        {result === 'good' && <p role="status">목소리가 잘 들려요. 이 크기로 답변하면 좋아요.</p>}
        {result === 'quiet' && <p role="status">목소리가 조금 작아요. 조금 더 크게 말하거나 마이크에 가까이 앉아 주세요.</p>}
        {result === 'denied' && (
          <p role="alert" className="error">
            {DENIED_GUIDE}
          </p>
        )}
        <a className="btn-primary" href={to('prepare/face')}>
          읽기 완료
        </a>
      </div>
    </PrepDialog>
  )
}
