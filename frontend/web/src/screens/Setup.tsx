import { FlowHeader, Gnb, PageTitle } from '../components/Layout'
import { to } from '../router'

const MODES = [
  {
    id: 'practice',
    name: '연습용',
    desc: '예상 질문 5개를 순서대로 진행해요. 원하지 않는 질문은 건너뛰고, 목록에서 원하는 질문으로 바로 갈 수 있어요.',
    points: ['답변마다 바로 피드백', '다시 말하기 질문당 5번까지', '질문별 시도 추이 리포트'],
  },
  {
    id: 'real',
    name: '실전용',
    desc: '실제 면접처럼 질문 5개를 이어서 끝까지 진행하고, 마지막에 종합 리포트를 받아요.',
    points: ['진행 중에는 피드백 없음', '질문당 답변 최대 2분', '종료 후 종합 리포트'],
  },
]

// TODO(F6-2): sample lines come from the persona prompts, selection goes into POST /sessions
const PERSONAS = [
  { id: 'friendly', name: '친절한 관리자', sample: '“문제 원인을 잘 짚었어요. 바꾼 뒤 정확도가 얼마나 올랐는지 덧붙이면 더 좋아요.”' },
  { id: 'strict', name: '엄격한 관리자', sample: '“결과가 빠졌습니다. 개선 전후 수치를 근거로 다시 말씀해 주세요.”' },
]

// TODO(F1-5): summary values come from the upload step and the choices on this screen
const SUMMARY = [
  ['지원 직무', 'AI 엔지니어'],
  ['모드', '연습용'],
  ['면접관', '친절한 관리자'],
  ['질문', '예상 질문 5개'],
  ['답변 시간', '질문당 최대 2분'],
  ['서류', '이력서 1건 · 공고 1건'],
]

export default function Setup() {
  return (
    <>
      <Gnb active="interview" />
      <FlowHeader step={1} />
      <main className="container">
        <PageTitle title="어떤 면접을 볼까요?" lead="모드와 면접관을 고르면 카메라·마이크를 확인하는 준비 단계로 넘어가요." />
        <div className="cols">
          <div className="col-main stack" style={{ gap: 24 }}>
            <section className="card" aria-labelledby="mode-t">
              <h2 id="mode-t">면접 모드</h2>
              <div className="row" style={{ alignItems: 'stretch' }}>
                {MODES.map((m, i) => (
                  <label key={m.id} className="choice">
                    <span className="choice-title">
                      <input type="radio" name="mode" defaultChecked={i === 0} />
                      {m.name}
                    </span>
                    <span className="sub">{m.desc}</span>
                    <ul className="checks">
                      {m.points.map((p) => (
                        <li key={p}>{p}</li>
                      ))}
                    </ul>
                  </label>
                ))}
              </div>
            </section>
            <section className="card" aria-labelledby="persona-t">
              <div className="stack-sm">
                <h2 id="persona-t">면접관</h2>
                <span className="sub">면접관에 따라 질문과 피드백의 말투만 달라져요. 평가 기준과 점수는 같아요.</span>
              </div>
              <div className="row" style={{ alignItems: 'stretch' }}>
                {PERSONAS.map((p, i) => (
                  <label key={p.id} className="choice">
                    <span className="choice-title">
                      <input type="radio" name="persona" defaultChecked={i === 0} />
                      {p.name}
                    </span>
                    <span className="sub">피드백 말투 예시</span>
                    <span className="sub" style={{ color: 'inherit' }}>
                      {p.sample}
                    </span>
                  </label>
                ))}
              </div>
            </section>
            <section className="card" aria-labelledby="rule-t">
              <h2 id="rule-t">진행 방식</h2>
              <ul className="grid sub" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(280px, 1fr))', gap: '10px 20px' }}>
                <li>질문은 음성으로 들려주고 화면에도 글로 보여줘요.</li>
                <li>답변은 종료 버튼을 누르거나, 2분이 지나거나, 10초 동안 말이 없으면 끝나요.</li>
                <li>답변하는 동안 자막은 보여주지 않아요. 답변을 마치면 전사를 볼 수 있어요.</li>
                <li>목소리와 시선은 점수로 매기지 않고, 고칠 수 있는 가이드로 알려줘요.</li>
              </ul>
            </section>
          </div>
          <aside className="card col-side" aria-labelledby="sum-t">
            <h2 id="sum-t">면접 요약</h2>
            <ul className="kv">
              {SUMMARY.map(([k, v]) => (
                <li key={k}>
                  <span>{k}</span>
                  <span>{v}</span>
                </li>
              ))}
            </ul>
            <a className="btn-primary setup-next" href={to('prepare')}>
              다음: 준비 →
            </a>
            <a className="btn-link" href={to('upload')}>
              서류 다시 올리기
            </a>
          </aside>
        </div>
      </main>
    </>
  )
}
