import { Chip, FlowHeader } from '../components/Layout'
import { to } from '../router'
import { QUESTIONS } from './sample'

// TODO(F4-2): all values come from the evaluation (BARS score, STAR, quotes) and voice metrics APIs
const STAR = [
  ['상황', true],
  ['과제', true],
  ['행동', true],
  ['결과', false],
] as const

// focus: needs attention this time (shown with its tip); the rest are shown as name + value only
const METRICS = [
  { name: '말 속도', value: '분당 146단어, 조금 빠름', focus: true, tip: '지난 시도(165단어)보다 느려졌어요. 문장 사이에 한 박자 쉬면 더 또렷해요.' },
  { name: '멈춤', value: '3초 넘는 멈춤 2회', focus: true, tip: '결과를 말하기 직전에 길게 멈췄어요. 결과를 미리 한 문장으로 정해 두세요.' },
  { name: '습관어', value: '음 3 · 그러니까 2', focus: false, tip: '' },
  { name: '음량', value: '적당', focus: false, tip: '' },
  { name: '톤', value: '일정', focus: false, tip: '' },
  { name: '떨림', value: '조금 있음', focus: true, tip: '첫 10초에 목소리가 떨렸어요. 첫 문장을 천천히 시작해 보세요.' },
  { name: '시선', value: '정면 응시 81%', focus: false, tip: '' },
]
const FOCUS = METRICS.filter((m) => m.focus)
const FINE = METRICS.filter((m) => !m.focus)

export default function PracticeFeedback() {
  return (
    <>
      <FlowHeader
        step={3}
        meta={
          <>
            <Chip>친절한 관리자</Chip>
            <Chip kind="primary">질문 1 / 5</Chip>
            <Chip kind="primary">시도 3 / 5</Chip>
            <Chip>답변 후 3.6초 만에 도착</Chip>
          </>
        }
      />
      <main className="container">
        <div className="cols">
          <div className="col-main stack-lg">
            <section className="stack" aria-labelledby="mq-t">
              <div className="row-between">
                <div className="row">
                  <Chip kind="primary">질문 1</Chip>
                  <Chip label="역량">{QUESTIONS[0].competency}</Chip>
                </div>
                <button type="button" className="btn">
                  질문 다시 듣기
                </button>
              </div>
              <h1 id="mq-t" className="question" tabIndex={-1}>
                {QUESTIONS[0].text}
              </h1>
            </section>
            <section className="card" aria-labelledby="score-t">
              <div className="row-between">
                <div className="stack-sm">
                  <h2 id="score-t">문제 해결 역량 (답변 내용)</h2>
                  <span className="sub">BARS 루브릭 기준 1~5점</span>
                </div>
                <span className="row">
                  <span className="score">
                    3<small> / 5</small>
                  </span>
                  <Chip kind="ok">지난 시도보다 +1</Chip>
                </span>
              </div>
              <p className="sub">3점 기준: 원인을 찾은 과정과 행동은 구체적이지만, 결과를 수치나 변화로 보여주지 못했어요.</p>
              <div className="stack-sm">
                <h3>답변 구조 (STAR)</h3>
                <div className="chips">
                  {STAR.map(([label, ok]) => (
                    <Chip key={label} kind={ok ? 'ok' : 'err'}>
                      {ok ? '✓' : '✕'} {label}
                    </Chip>
                  ))}
                </div>
              </div>
            </section>
            <section className="card" aria-label="피드백">
              <div className="inset tone-ok">
                <h3>잘한 점, 유지하세요</h3>
                <p className="prose">원인을 데이터로 확인한 과정이 분명해요.</p>
                <p className="quote">“클래스별 정확도를 나눠 보니 부정 리뷰에서만 성능이 낮았고, 라벨이 섞여 있는 걸 확인했습니다.”</p>
              </div>
              <div className="stack-sm">
                <h3>고칠 점, 이것 하나만 바꿔 보세요</h3>
                <p className="prose">개선 결과가 빠졌어요.</p>
                <p className="quote">“라벨을 다시 정리하고 학습을 다시 돌렸습니다.”</p>
                <div className="inset tone-ok">
                  <strong>이렇게 바꿔 말해 보세요</strong>
                  <p className="voice">&quot;라벨을 정리한 뒤 정확도가 71%에서 84%로 올랐습니다.&quot;</p>
                </div>
              </div>
              <div className="row">
                {/* TODO(F4-2): retry (max 5 per question) / next question / question report */}
                <a className="btn-primary" href={to('practice')}>
                  다시 말하기 (2번 남음)
                </a>
                <a className="btn" href={to('practice')}>
                  다음 질문
                </a>
                <a className="btn" href={to('practice/report')}>
                  질문 리포트 보기
                </a>
              </div>
            </section>
          </div>
          <aside className="col-side stack-lg">
            <section className="card" aria-labelledby="voice-t">
              <h2 id="voice-t">말하기와 시선</h2>
              <div className="stack-sm">
                <h3>이번에 신경 쓸 것</h3>
                <ul className="stack">
                  {FOCUS.map((m) => (
                    <li key={m.name} className="stack-sm">
                      <span className="row-between">
                        <strong>{m.name}</strong>
                        <Chip kind="warn">{m.value}</Chip>
                      </span>
                      <span className="sub">{m.tip}</span>
                    </li>
                  ))}
                </ul>
              </div>
              <div className="stack-sm">
                <h3>괜찮아요</h3>
                <ul className="grid grid-sm">
                  {FINE.map((m) => (
                    <li key={m.name} className="inset">
                      <strong>{m.name}</strong>
                      <span className="sub">{m.value}</span>
                    </li>
                  ))}
                </ul>
              </div>
            </section>
          </aside>
        </div>
      </main>
    </>
  )
}
