import { PageTitle, Placeholder } from '../components/Layout'
import { PrepHeader } from '../components/Prep'
import { to } from '../router'

export default function PrepareFace() {
  return (
    <div className="screen">
      <PrepHeader />
      <main className="container face">
        <PageTitle title="정면을 바라보고 얼굴을 화면에 맞춰주세요" lead="더 정확한 분석을 위해 얼굴이 화면 중앙에 오도록 해주세요." />
        <section className="card" aria-label="정면 맞추기">
          <div className="frame">
            {/* TODO(F2-3, F10): camera preview with the face-in-guide check */}
            <Placeholder dark label="정면 안내 카메라 미리보기" task="F2-3" className="video" />
            <b className="tl" aria-hidden="true" />
            <b className="tr" aria-hidden="true" />
            <b className="bl" aria-hidden="true" />
            <b className="br" aria-hidden="true" />
          </div>
          <div className="row-between actions">
            <a className="btn" href={to('prepare/speak')}>
              이전
            </a>
            <a className="btn-primary" href={to('prepare/routine')}>
              다음
            </a>
          </div>
        </section>
      </main>
    </div>
  )
}
