import { Chip, FlowHeader, PageTitle } from '../components/Layout'
import { to } from '../router'

// TODO(F5-2): poll the analysis job and enable the report link when it finishes
const STAGES = [
  ['음성을 글로 옮기기', '완료'],
  ['답변 내용 분석', '완료'],
  ['목소리와 시선 분석', '진행 중'],
  ['종합 리포트 작성', '대기'],
] as const

const KIND = { 완료: 'ok', '진행 중': 'primary', 대기: '' } as const

export default function Finish() {
  return (
    <div className="screen">
      <FlowHeader
        step={4}
        meta={
          <>
            <Chip>엄격한 관리자</Chip>
            <Chip kind="primary">질문 5개</Chip>
          </>
        }
      />
      <main className="container narrow wide">
        <PageTitle title="면접이 끝났어요" lead="답변을 분석하고 있어요. 잠시만 기다려 주세요." />
        <section className="card" aria-label="분석 진행 상황">
          <ol className="stack">
            {STAGES.map(([label, state]) => (
              <li key={label} className="row-between">
                <span>{label}</span>
                <Chip kind={KIND[state]}>{state}</Chip>
              </li>
            ))}
          </ol>
          <div className="bar" aria-hidden="true">
            <i style={{ width: '60%' }} />
          </div>
          <p className="sub">분석이 끝나면 리포트를 열 수 있어요.</p>
          <a className="btn-primary" href={to('report')}>
            종합 리포트 보기
          </a>
          <a className="btn" href={to('history')}>
            마이페이지에서 나중에 보기
          </a>
        </section>
      </main>
    </div>
  )
}
