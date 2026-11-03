import type { Mode, Persona } from '../api/types'
import { FlowHeader, PageTitle } from '../components/Layout'
import { to } from '../router'
import { draftReady, startSession, updateDraft, useSession } from '../session'
import { clearBaseline } from '../vision/observer'

const MODES: { id: Mode; name: string; desc: string; points: string[] }[] = [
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

// TODO(F6-2): sample lines come from the persona prompts
const PERSONAS: { id: Persona; name: string; sample: string }[] = [
  { id: 'friendly', name: '친절한 관리자', sample: '“문제 원인을 잘 짚었어요. 바꾼 뒤 정확도가 얼마나 올랐는지 덧붙이면 더 좋아요.”' },
  { id: 'strict', name: '엄격한 관리자', sample: '“결과가 빠졌습니다. 개선 전후 수치를 근거로 다시 말씀해 주세요.”' },
]

export default function Setup() {
  const { draft } = useSession()
  const ready = draftReady(draft)
  // The session is created here so question generation runs behind the preparation steps
  function begin() {
    clearBaseline() // a new interview takes its own facing baseline
    startSession()
    location.hash = to('prepare')
  }
  return (
    <div className="screen">
      <FlowHeader step={1} />
      <main className="container">
        <PageTitle className="none" title="어떤 면접을 볼까요?" lead="모드와 면접관을 고르면 카메라·마이크를 확인하는 준비 단계로 넘어가요." />
        <div className="fit-row fit">
          <div className="card col">
            <fieldset>
              <legend>면접 모드</legend>
              <div className="row row-stretch">
                {MODES.map((m) => (
                  <label key={m.id} className="choice">
                    <span className="choice-title">
                      <input type="radio" name="mode" checked={draft.mode === m.id} onChange={() => updateDraft({ mode: m.id })} />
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
            </fieldset>
          </div>
          <div className="card col">
            <fieldset>
              <legend>면접관</legend>
              <p className="sub">면접관에 따라 질문과 피드백의 말투만 달라져요. 평가 기준과 점수는 같아요.</p>
              <div className="row row-stretch">
                {PERSONAS.map((p) => (
                  <label key={p.id} className="choice">
                    <span className="choice-title">
                      <input type="radio" name="persona" checked={draft.persona === p.id} onChange={() => updateDraft({ persona: p.id })} />
                      {p.name}
                    </span>
                    <span className="voice">{p.sample}</span>
                  </label>
                ))}
              </div>
            </fieldset>
          </div>
        </div>
        <div className="row-between actions none">
          <a className="btn" href={to('upload')}>
            서류 다시 올리기
          </a>
          {!ready && <p className="sub">서류 업로드에서 이력서와 공고를 먼저 넣어 주세요.</p>}
          <button type="button" className="btn-primary setup-next" disabled={!ready} onClick={begin}>
            준비 시작
          </button>
        </div>
      </main>
    </div>
  )
}
