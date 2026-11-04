import { useState } from 'react'
import { CameraView } from '../components/Camera'
import { Chip, PageTitle } from '../components/Layout'
import { PrepHeader, Waveform } from '../components/Prep'
import { DENIED_GUIDE, useMicLevel } from '../mic'
import { to } from '../router'
import { cameraDeniedGuide,CAMERA_LOST_GUIDE, useCamera } from '../vision/camera'

const MicIcon = () => (
  <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <rect x="9" y="3" width="6" height="12" rx="3" />
    <path d="M5 11a7 7 0 0 0 14 0M12 18v3" />
  </svg>
)

const SpeakerIcon = () => (
  <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <path d="M4 9v6h4l5 4V5L8 9H4z" />
    <path d="M16 9a4 4 0 0 1 0 6M18.5 6.5a8 8 0 0 1 0 11" />
  </svg>
)

export default function Prepare() {
  const [mic, setMic] = useState(false)
  const { denied, stream } = useMicLevel(mic)
  // Speaker check: the interviewer voice greets (TTS clip made once with the server's model and voice); the bars follow it
  const [clip, setClip] = useState<HTMLAudioElement | null>(null)
  const camera = useCamera()
  function toggleClip() {
    if (clip) {
      clip.pause()
      return setClip(null)
    }
    const audio = new Audio(`${import.meta.env.BASE_URL}greeting.mp3`)
    audio.onended = audio.onerror = () => setClip(null)
    audio.play().catch(() => setClip(null))
    setClip(audio)
  }
  return (
    <div className="screen">
      <PrepHeader />
      <main className="container">
        <PageTitle className="none" title="환경 체크" lead="카메라, 마이크, 스피커가 잘 되는지 확인해요. 모두 확인되면 다음으로 넘어갈 수 있어요." />
        <section className="fit-row fit" aria-labelledby="env-t">
          <h2 id="env-t" className="sr-only">
            장치 확인
          </h2>
          <div className="card flex-3">
            <div className="row-between">
              <h3>카메라 확인</h3>
              {camera.status === 'on' ? (
                <Chip kind="ok">확인 완료</Chip>
              ) : camera.status === 'denied' || camera.status === 'lost' ? (
                <Chip kind="warn">카메라 꺼짐</Chip>
              ) : (
                <Chip>확인 중</Chip>
              )}
            </div>
            <CameraView label="카메라 미리보기" className="video fill-video" />
            {camera.status === 'denied' && <p className="sub">{cameraDeniedGuide(camera.reason)}</p>}
            {camera.status === 'lost' && <p className="sub">{CAMERA_LOST_GUIDE}</p>}
            <ul className="row sub dots">
              <li>미리보기는 녹화되지 않아요</li>
              <li>기본 카메라와 기본 마이크를 써요</li>
              <li>영상은 분석에만 쓰이고 저장되지 않아요</li>
            </ul>
          </div>
          <div className="fit-col flex-2">
            <div className="card fill center-y">
              <h3 className="row">
                <MicIcon />
                마이크 확인
              </h3>
              <Waveform source={stream} label="내 목소리 음량 표시" />
              {mic && !denied && <p className="sub">말해 보세요. 목소리에 맞춰 막대가 움직이면 마이크가 잘 연결된 거예요.</p>}
              {denied && (
                <p role="alert" className="error">
                  {DENIED_GUIDE}
                </p>
              )}
              <button type="button" className="btn self-start" aria-pressed={mic} onClick={() => setMic(!mic)}>
                {mic ? '중지' : '테스트 시작'}
              </button>
            </div>
            <div className="card fill center-y">
              <h3 className="row">
                <SpeakerIcon />
                스피커 확인
              </h3>
              <Waveform source={clip} label="재생 소리 음량 표시" />
              <button type="button" className="btn self-start" aria-pressed={!!clip} onClick={toggleClip}>
                {clip ? '중지' : '소리 듣기'}
              </button>
            </div>
          </div>
        </section>
        <div className="row-between actions none">
          <a className="btn" href={to('setup')}>
            이전
          </a>
          <a className="btn-primary" href={to('prepare/speak')}>
            다음
          </a>
        </div>
      </main>
    </div>
  )
}
