import { useState } from 'react'
import { createPortal } from 'react-dom'
import { cameraOffText, retryCamera, useCameraVideo } from '../vision/camera'

// My webcam, mirrored like a selfie view (F10-2). Opens the camera when shown; without it a dark slot says why and
// offers to turn it back on (no reload, which would lose the interview kept in memory). A retry that the browser
// refuses at once (camera blocked, another app holding it) says so, instead of looking like nothing happened.
// toast: a slot too small for the hint (the interview's corner view) shows it as a toast at the top centre instead;
// it covers the header, so it can be closed, and the next failed retry shows it again.
export function CameraView({ label, className = '', toast = false }: { label: string; className?: string; toast?: boolean }) {
  const { ref, status, camera } = useCameraVideo()
  const [closed, setClosed] = useState(false)
  if (status === 'on') return <video ref={ref} className={`cam ${className}`} muted playsInline autoPlay aria-label={label} />
  const off = status === 'denied' || status === 'lost'
  const text = cameraOffText(camera)
  return (
    <div className={`placeholder dark cam-off ${className}`} role="group" aria-label={label}>
      <span>{off ? text.title : '카메라 켜는 중…'}</span>
      {off && text.hint && !toast && (
        <span className="cam-hint" role="status">
          {text.hint}
        </span>
      )}
      {off && text.hint && toast && !closed &&
        createPortal(
          <div className="toast" role="status">
            <span>{text.hint}</span>
            <button type="button" className="toast-close" aria-label="안내 닫기" onClick={() => setClosed(true)}>
              ✕
            </button>
          </div>,
          document.body,
        )}
      {off && (
        <button
          type="button"
          className="btn"
          onClick={() => {
            setClosed(false)
            void retryCamera()
          }}
        >
          카메라 다시 켜기
        </button>
      )}
    </div>
  )
}
