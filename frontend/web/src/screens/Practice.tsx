import { Chip, FlowHeader, Placeholder } from '../components/Layout'
import { to } from '../router'
import { QUESTIONS } from './sample'

// TODO(F4-2): questions, attempt counts and the current index come from the session API
const STATUS = ['시도 3', '대기', '대기', '대기', '대기']

export default function Practice() {
  const q = QUESTIONS[0]
  return (
    <>
      <FlowHeader
        step={3}
        meta={
          <>
            <Chip>친절한 관리자</Chip>
            <Chip kind="primary">질문 1 / 5</Chip>
            <Chip kind="primary">시도 3 / 5</Chip>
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
              {/* TODO(F2-3): webcam preview, recording, 10s silence auto stop; TODO(F10): gaze overlay */}
              <div className="stage">
                <span className="stage-badge chips">
                  <Chip kind="err">답변 중</Chip>
                  <Chip kind="err">01:12 / 02:00</Chip>
                </span>
                <Placeholder dark label="카메라와 음성 파형" task="F2-3" className="video" />
              </div>
              <span className="chips">
                <Chip>마이크 정상</Chip>
                <Chip>소리 들려요</Chip>
                <Chip>시선 측정 중</Chip>
              </span>
              <div className="row-between actions">
                <span className="row">
                  <button type="button" className="btn">
                    처음부터 다시 답변
                  </button>
                  <button type="button" className="btn-link">
                    이 질문 건너뛰기
                  </button>
                </span>
                <a className="btn-primary" href={to('practice/feedback')}>
                  답변 완료
                </a>
              </div>
            </section>
          </div>
          <aside className="col-side stack-lg">
            <section className="card" aria-labelledby="list-t">
              <div className="stack-sm">
                <h2 id="list-t">질문 목록</h2>
                <span className="sub">눌러서 바로 이동</span>
              </div>
              <ol className="item-list stack-sm">
                {QUESTIONS.map((x, i) => (
                  <li key={x.text} aria-current={i === 0 ? 'true' : undefined}>
                    <span className="stack-sm grow">
                      <strong>
                        {i + 1} {x.competency}
                      </strong>
                      <span className="sub">{x.text}</span>
                    </span>
                    <Chip kind={i === 0 ? 'primary' : ''}>{STATUS[i]}</Chip>
                  </li>
                ))}
              </ol>
            </section>
            <section className="card" aria-labelledby="guide-t">
              <h2 id="guide-t">답변 가이드</h2>
              <p className="sub">상황 → 과제 → 행동 → 결과 순서로 말해 보세요.</p>
              <p className="sub">지난 시도에서 결과(수치)가 빠졌어요.</p>
              <p className="sub">10초 동안 말이 없으면 답변이 자동으로 끝나요. 답변하는 동안 자막은 나오지 않아요.</p>
            </section>
          </aside>
        </div>
      </main>
    </>
  )
}
