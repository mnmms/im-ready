import { PrepDialog } from '../components/Prep'
import { to } from '../router'

export default function SpeakRetry() {
  return (
    <PrepDialog>
      <div className="dialog" role="alertdialog" aria-modal="true" aria-labelledby="rt-t" aria-describedby="rt-d">
        <svg className="icon-err" width="36" height="36" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
          <circle cx="12" cy="12" r="10" />
          <path d="M12 7v6M12 17h.01" />
        </svg>
        <h1 id="rt-t" tabIndex={-1}>
          목소리가 인식되지 않았어요.
        </h1>
        <p id="rt-d" className="sub">
          마이크 가까이에서 또렷하게 읽어 주세요.
        </p>
        <a className="btn-primary" href={to('prepare/speak')}>
          다시 시도
        </a>
      </div>
    </PrepDialog>
  )
}
