import { cameraOffText, retryCamera, useCameraVideo } from '../vision/camera'

// My webcam, mirrored like a selfie view (F10-2). Opens the camera when shown; without it a dark slot says why and
// offers to turn it back on (no reload, which would lose the interview kept in memory). A retry that the browser
// refuses at once (camera blocked, another app holding it) says so, instead of looking like nothing happened.
export function CameraView({ label, className = '' }: { label: string; className?: string }) {
  const { ref, status, camera } = useCameraVideo()
  if (status === 'on') return <video ref={ref} className={`cam ${className}`} muted playsInline autoPlay aria-label={label} />
  const off = status === 'denied' || status === 'lost'
  const text = cameraOffText(camera)
  return (
    <div className={`placeholder dark cam-off ${className}`} role="group" aria-label={label}>
      <span>{off ? text.title : '카메라 켜는 중…'}</span>
      {off && text.hint && (
        <span className="cam-hint" role="status">
          {text.hint}
        </span>
      )}
      {off && (
        <button type="button" className="btn" onClick={retryCamera}>
          카메라 다시 켜기
        </button>
      )}
    </div>
  )
}
