import { PrepDialog } from '../components/Prep'
import { to } from '../router'

export default function SpeakTest() {
  // TODO(F1-5): count down 5s, listen through the microphone and go to the retry notice when no voice is heard
  return (
    <PrepDialog>
      <div className="dialog" role="dialog" aria-modal="true" aria-labelledby="sp-t">
        <svg className="icon-primary" width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
          <circle cx="12" cy="13" r="8" />
          <path d="M12 9v4l2.5 2M9.5 2.5h5" />
        </svg>
        <strong className="countdown" role="timer" aria-label="남은 시간 5초">
          00:05
        </strong>
        <h1 id="sp-t" tabIndex={-1}>
          아래 문장을 5초 안에 읽어주세요.
        </h1>
        <div className="inset">
          <strong>“저는 새로운 도전을 좋아하고, 팀과 함께 성장하는 것을 즐깁니다.”</strong>
        </div>
        <a className="btn-primary" href={to('prepare/face')}>
          읽기 완료
        </a>
        <a className="btn" href={to('prepare/retry')}>
          목소리가 인식되지 않았을 때
        </a>
      </div>
    </PrepDialog>
  )
}
