import { Chip, FlowHeader, Placeholder } from '../components/Layout'
import { to } from '../router'
import { QUESTIONS } from './sample'

export default function Real() {
  const q = QUESTIONS[0]
  return (
    <>
      <FlowHeader
        step={3}
        meta={
          <>
            <Chip>엄격한 관리자</Chip>
            <Chip kind="primary">질문 1 / 5</Chip>
          </>
        }
      />
      <main className="container">
        <div className="cols">
          <div className="col-main stack-lg">
            <section className="stack" aria-labelledby="q-t">
              <div className="row-between">
                <span className="row">
                  <Chip kind="primary">질문 1</Chip>
                  <Chip label="역량">{q.competency}</Chip>
                  <Chip label="이력서">감성 분류 모델 졸업 프로젝트</Chip>
                </span>
                {/* TODO(F2-3): replay the TTS audio */}
                <button type="button" className="btn">
                  질문 다시 듣기
                </button>
              </div>
              <h1 id="q-t" className="question" tabIndex={-1}>
                {q.text}
              </h1>
            </section>
            <section className="card" aria-label="답변 녹음">
              {/* TODO(F5-2, F2-3): webcam preview and recording; the next question starts automatically at 2 min or 10s of silence */}
              <div className="stage">
                <span className="stage-badge chips">
                  <Chip kind="err">답변 중</Chip>
                  <Chip>마이크 정상</Chip>
                </span>
                <Placeholder dark label="카메라와 음성 파형" task="F5-2" className="video" />
              </div>
              <div className="row-between actions">
                <span className="sub">남은 시간 01:48</span>
                <a className="btn-primary" href={to('finish')}>
                  답변 완료하고 다음 질문
                </a>
              </div>
            </section>
          </div>
          <aside className="card col-side" aria-labelledby="order-t">
            <h2 id="order-t">질문 순서</h2>
            <ol className="item-list stack-sm">
              {QUESTIONS.map((x, i) => (
                <li key={x.text} aria-current={i === 0 ? 'true' : undefined}>
                  <span>
                    <strong>{i + 1}</strong> {x.competency}
                  </span>
                  <Chip kind={i === 0 ? 'primary' : ''}>{i === 0 ? '지금 답변 중' : '대기'}</Chip>
                </li>
              ))}
            </ol>
            <p className="sub">
              실전에서는 답변 중 피드백이 보이지 않아요. 2분이 지나거나 10초 동안 말이 없으면 다음 질문으로 넘어가요.
              모두 끝나면 종합 리포트를 드려요.
            </p>
          </aside>
        </div>
      </main>
    </>
  )
}
