import { Chip, FlowHeader, PageTitle, Placeholder } from '../components/Layout'
import { to } from '../router'
import { restartPractice, useSession } from '../session'
import { visionOverall } from '../vision/guide'
import { QUESTIONS } from './sample'

// TODO(F5-2): everything below comes from the session report API (REQ-07); values are the canvas sample
// feedback: the per-question evaluation line (items[].evaluation_feedback)
const COMPETENCIES = [
  { score: 3, delta: '+1', note: '원인 분석은 구체적이지만 결과 수치가 약해요.', feedback: '원인을 찾은 과정은 구체적이지만, 개선 결과를 수치로 말하지 않았어요.', quote: '부정 리뷰에서만 성능이 낮았고, 라벨이 섞여 있는 걸 확인했습니다.' },
  { score: 4, delta: '+1', note: '검색 방식을 비교한 근거가 분명해요.', feedback: '검색 방식을 비교한 근거와 결과가 함께 있어요.', quote: 'BM25와 임베딩 검색을 섞었더니 정답 문서가 상위 3개에 드는 비율이 올랐습니다.' },
  { score: 2, delta: '같음', note: '어떤 문제를 어떻게 확인했는지 말하지 않았어요.', feedback: '실제로 한 일 대신 일반론으로 답했어요. 어떤 문제를 어떻게 확인했는지 말해 주세요.', quote: '데이터를 깨끗하게 정리하는 게 중요하다고 생각합니다.', weakest: true },
  { score: 3, delta: '같음', note: '합의 과정은 있지만 내 역할이 흐려요.', feedback: '합의 과정은 있지만 내가 한 역할이 흐려요.', quote: '팀원들과 이야기해서 결국 PyTorch로 정했습니다.' },
  { score: 4, delta: '+1', note: '학습 계획과 적용 결과가 이어져요.', feedback: '학습 계획과 적용 결과가 이어져요.', quote: '2주 동안 공식 튜토리얼로 LangChain을 익혀 챗봇에 붙였습니다.' },
]

const METRICS = [
  ['말 속도', '분당 152단어, 조금 빠름', '긴장되는 질문 3에서 가장 빨랐어요(분당 171단어).'],
  ['멈춤', '21회 · 가장 긴 멈춤 4.2초', '질문 3에서 가장 길게 멈췄어요.'],
  ['음량', '적당', '질문 5까지 고르게 유지했어요.'],
  ['톤', '질문 3에서 높아짐', '어려운 질문에서 목소리가 올라갔어요. 천천히 숨을 고르고 시작하면 안정돼요.'],
  ['떨림', '적음', '첫 질문 초반에만 조금 있었어요.'],
]
// Canvas sample for gaze and posture when the report is opened without a session
const SAMPLE_VISION = [
  ['시선', '정면 응시 평균 84% · 시선 이탈 3회', '답을 떠올릴 때 시선이 위로 갔어요.'],
  ['자세', '어깨 수평 기울기 최대 1.8° · 두부 측방 경사 최대 1.1° · 기운 시간 최대 9%', ''],
]

const HABITS = [
  ['"음" 6회', '답변 첫머리에서 주로 나왔어요. "음" 대신 1초 멈춘 뒤 결론부터 말하면 좋아요.'],
  ['"어" 3회', '문장을 이을 때 나왔어요. 문장을 짧게 끊고 숨을 한 번 쉰 뒤 다음 문장을 시작하면 좋아요.'],
]

// TODO(F5-2): the model answer is generated per question and shown only for the question being opened
const MODEL_ANSWER =
  '“라벨링 기준이 사람마다 달라 같은 문장이 다른 감성으로 붙어 있었습니다(상황). 학습 전에 기준을 맞추는 게 제 과제였습니다(과제). 불일치 문장 1,200개를 뽑아 기준표를 만들고 팀원 둘과 다시 라벨링했습니다(행동). 정확도가 6%p 올랐고, 이후 데이터 수집 때 기준표부터 공유하고 있습니다(결과).”'

export default function Report() {
  const { session, results } = useSession()
  // F10-3: gaze and posture over the session's answers (the last attempt of each question), numbers and a guide only
  const v = session ? visionOverall(session.questions.map((q) => results[q.id]?.at(-1)?.vision ?? null)) : null
  const visionRows = v ? [['시선', v.gaze, v.tip], ['자세', v.posture, '']] : SAMPLE_VISION
  return (
    <>
      <FlowHeader
        step={4}
        meta={
          <>
            <Chip>엄격한 관리자</Chip>
            <Chip kind="primary">질문 5개</Chip>
          </>
        }
      />
      <main className="container sections">
        <div className="row-between">
          <PageTitle title="종합 리포트" lead="26.10.26 · 11분 20초" />
          {/* TODO(F5-2): open practice on the weakest competency (POST /sessions with source_session_id, focus_competency_id) */}
          <a className="btn-primary" href={to('prepare/routine')} onClick={restartPractice}>
            약한 역량 연습하러 가기
          </a>
        </div>
        <section className="stack" aria-labelledby="sum-t">
          <h2 id="sum-t">총평</h2>
          <p className="prose">
            문제를 데이터로 확인하고 기술을 비교한 근거를 대는 힘이 좋아요. 다만 데이터 품질 질문에서는 실제로 한 일
            대신 일반론을 말했고, 여러 답변에서 결과 수치가 빠졌어요. 끝에 &quot;무엇이 얼마나 나아졌는지&quot;를 한
            문장 붙이면 좋아요.
          </p>
        </section>
        <section className="stack" aria-labelledby="next-t">
          <h2 id="next-t">다음 연습 과제</h2>
          <p className="prose">
            &quot;데이터 이해&quot;가 이번 실전에서 가장 낮았고, 지난 실전과 점수가 같아요. 연습 모드에서 이 역량 질문을
            골라 실제로 한 일과 결과 수치를 넣어 답하면 점수를 올릴 수 있어요.
          </p>
          <a className="btn-primary self-start" href={to('prepare/routine')} onClick={restartPractice}>
            데이터 이해 질문 연습하기
          </a>
        </section>
        <section className="card" aria-labelledby="comp-t">
          <div className="stack-sm">
            <h2 id="comp-t">역량별 점수와 근거</h2>
            <span className="sub">답변 내용만 평가했어요(루브릭 v1). 말하기 지표는 아래에 따로 있어요.</span>
          </div>
          {/* TODO(F5-2): radar/bar chart of the five competency scores */}
          <Placeholder label="역량별 점수 차트" task="F5-2" className="chart" />
          <ul className="grid grid-comp">
            {COMPETENCIES.map((c, i) => (
              <li key={QUESTIONS[i].competency} className={`inset${c.weakest ? ' tone-warn' : ''}`}>
                <span className="row-between">
                  <strong>{QUESTIONS[i].competency}</strong>
                  <span className="row">
                    {c.weakest && <Chip kind="warn">가장 약한 역량</Chip>}
                    <Chip kind={c.delta === '같음' ? '' : 'ok'}>지난 실전 {c.delta}</Chip>
                  </span>
                </span>
                <span className="score">
                  {c.score}
                  <small> / 5</small>
                </span>
                <span className="sub">{c.note}</span>
                <span className="quote">“{c.quote}”</span>
                {c.weakest && (
                  <a className="btn" href={to('prepare/routine')} onClick={restartPractice}>
                    이 역량 연습하기
                  </a>
                )}
              </li>
            ))}
          </ul>
        </section>
        <div className="cols">
          <section className="card col" aria-labelledby="sw-t">
            <h2 id="sw-t">강점과 보완점</h2>
            <h3>강점</h3>
            <ul className="checks">
              <li>문제 원인을 데이터로 확인하고 말해요.</li>
              <li>기술 선택 이유를 비교 근거와 함께 설명해요.</li>
            </ul>
            <h3>보완점</h3>
            <ul className="dots">
              <li>5개 답변 중 3개에서 결과 수치가 빠졌어요.</li>
              <li>데이터 이해 질문에 실제 경험 대신 일반론으로 답했어요.</li>
            </ul>
          </section>
          <section className="card col" aria-labelledby="habit-t">
            <div className="row-between">
              <h2 id="habit-t">습관어 교정</h2>
              <span className="row">
                <Chip>총 9회</Chip>
                <Chip>지난 실전 11회</Chip>
              </span>
            </div>
            <ul className="stack">
              {HABITS.map(([word, tip]) => (
                <li key={word} className="stack-sm">
                  <strong>{word}</strong>
                  <span className="sub">{tip}</span>
                </li>
              ))}
            </ul>
          </section>
        </div>
        <section className="card" aria-labelledby="voice-t">
          <div className="stack-sm">
            <h2 id="voice-t">말하기와 시선</h2>
            <span className="sub">점수에 더하지 않았어요.</span>
          </div>
          <ul className="grid">
            {[...METRICS, ...visionRows].map(([name, value, tip]) => (
              <li key={name} className="inset">
                <strong>{name}</strong>
                <span>{value}</span>
                <span className="sub">{tip}</span>
              </li>
            ))}
          </ul>
        </section>
        <section className="card" aria-labelledby="perq-t">
          <h2 id="perq-t">질문별 피드백</h2>
          <ol className="stack">
            {QUESTIONS.map((q, i) => (
              <li key={q.text} className="inset">
                <span className="row-between">
                  <span className="row">
                    <Chip kind="primary">질문 {i + 1}</Chip>
                    <Chip label="역량">{q.competency}</Chip>
                  </span>
                  <strong>{COMPETENCIES[i].score} / 5</strong>
                </span>
                <span className="voice">{q.text}</span>
                <span className="sub">{COMPETENCIES[i].feedback}</span>
                <details>
                  <summary>전사와 모범 답안 보기</summary>
                  {/* TODO(F5-2): transcript of the answer, then the generated model answer */}
                  {i === 2 ? (
                    <p className="quote voice">{MODEL_ANSWER}</p>
                  ) : (
                    <p className="quote">답변 전사와 모범 답안이 여기에 표시돼요.</p>
                  )}
                </details>
              </li>
            ))}
          </ol>
        </section>
      </main>
    </>
  )
}
