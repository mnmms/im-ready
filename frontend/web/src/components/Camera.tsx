import { useCameraVideo } from '../vision/camera'

// My webcam, mirrored like a selfie view (F10-2). Opens the camera when shown; without it a dark slot says why.
export function CameraView({ label, className = '' }: { label: string; className?: string }) {
  const { ref, status } = useCameraVideo()
  if (status === 'on') return <video ref={ref} className={`cam ${className}`} muted playsInline autoPlay aria-label={label} />
  return (
    <div className={`placeholder dark ${className}`} role="img" aria-label={label}>
      {status === 'denied' ? '카메라 꺼짐' : '카메라 켜는 중…'}
    </div>
  )
}
