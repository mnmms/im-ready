import { retryCamera, useCameraVideo } from '../vision/camera'

const OFF_TEXT = { denied: '카메라 꺼짐', lost: '카메라가 꺼졌어요' } as const

// My webcam, mirrored like a selfie view (F10-2). Opens the camera when shown; without it a dark slot says why and
// offers to turn it back on (no reload, which would lose the interview kept in memory)
export function CameraView({ label, className = '' }: { label: string; className?: string }) {
  const { ref, status } = useCameraVideo()
  if (status === 'on') return <video ref={ref} className={`cam ${className}`} muted playsInline autoPlay aria-label={label} />
  const off = status === 'denied' || status === 'lost'
  return (
    <div className={`placeholder dark cam-off ${className}`} role="group" aria-label={label}>
      <span>{off ? OFF_TEXT[status] : '카메라 켜는 중…'}</span>
      {off && (
        <button type="button" className="btn" onClick={retryCamera}>
          카메라 다시 켜기
        </button>
      )}
    </div>
  )
}
