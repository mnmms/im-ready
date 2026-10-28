import { Chip, FlowHeader, PageTitle, Placeholder } from '../components/Layout'
import { to } from '../router'

export default function Prepare() {
  return (
    <>
      <FlowHeader
        step={2}
        meta={
          <>
            <Chip kind="primary">연습용</Chip>
            <Chip>AI 엔지니어</Chip>
            <Chip>친절한 관리자</Chip>
            <Chip>예상 질문 5개</Chip>
          </>
        }
      />
      <main className="container">
        <PageTitle
          title="시작하기 전에, 잠깐 숨 고르기"
          lead="카메라와 마이크를 확인하고 1분만 호흡을 정리해요. 준비가 되면 언제든 바로 시작할 수 있어요."
        />
        <div className="cols">
          <section className="card col" aria-labelledby="cam-t">
            <h2 id="cam-t">카메라 확인</h2>
            {/* TODO(F10 vision, F2-3): getUserMedia preview and face-in-guide check */}
            <Placeholder label="카메라 미리보기" task="F2-3" className="video" />
            <ul className="stack-sm sub">
              <li>미리보기 · 녹화되지 않아요</li>
              <li>기본 마이크 · 기본 카메라</li>
              <li>영상은 분석에만 쓰이고 저장되지 않아요</li>
            </ul>
          </section>
          <section className="card col" aria-labelledby="routine-t">
            <div className="row-between">
              <h2 id="routine-t">준비 루틴</h2>
              <Chip>약 1분</Chip>
            </div>
            <div className="inset">
              <strong>1 호흡 고르기</strong>
              {/* TODO(F1-5): breathing timer (4s in / 4s hold / 4s out, 3 rounds) */}
              <span className="sub">4초 들이쉬고 · 4초 멈추고 · 4초 내쉬기 · 0/3회</span>
            </div>
            <div className="inset">
              <strong>2 마이크 테스트</strong>
              <span className="sub">아래 문장을 소리 내어 읽어보세요. “안녕하세요, 오늘 면접 잘 부탁드립니다.”</span>
              {/* TODO(F2-3): live pitch/volume graph from the microphone */}
              <Placeholder label="목소리 높낮이 그래프" task="F2-3" />
              <button type="button" className="btn" style={{ alignSelf: 'flex-start' }}>
                다시 테스트
              </button>
            </div>
            <a className="btn-primary" href={to('practice')}>
              준비됐어요, 면접 시작
            </a>
            <a className="btn-link" href={to('practice')}>
              루틴 건너뛰고 바로 시작
            </a>
          </section>
        </div>
      </main>
    </>
  )
}
