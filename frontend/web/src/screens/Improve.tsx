import { Chip, Gnb, PageTitle, Placeholder } from '../components/Layout'
import { to } from '../router'

// TODO(F4-2, F7-2): rows come from comparing two attempts of the same question (previous vs latest)
const ROWS = [
  ['STAR 구조', '결과(R) 없음', '상황 → 과제 → 행동 → 결과', '완성'],
  ['근거 수치', '없음', '정확도 71% → 84%', '추가'],
  ['말 속도', '분당 165단어, 빠름', '분당 138단어, 적당', '나아짐'],
  ['3초 넘는 멈춤', '4회', '1회', '3회 줄음'],
  ['습관어', '음 5 · 그러니까 2', '음 1', '6회 줄음'],
  ['시선 정면 응시', '64%', '86%', '나아짐'],
]

export default function Improve() {
  return (
    <>
      <Gnb active="improve" />
      <main className="container">
        <PageTitle title="연습 개선 결과" lead="같은 질문의 이전 답변과 이번 답변을 비교해요." />
        <section className="card" aria-labelledby="cmp-t">
          <div className="row-between">
            <h2 id="cmp-t">문제 해결 역량 2단계 올랐어요</h2>
            <span className="row">
              <span className="score">
                2<small> / 5</small>
              </span>
              →
              <span className="score">
                4<small> / 5</small>
              </span>
            </span>
          </div>
          <span className="chips">
            <Chip>마지막 시도</Chip>
            <Chip>4회차</Chip>
            <Chip>10.26</Chip>
          </span>
        </section>
        <div className="cols">
          <section className="card col" aria-labelledby="rows-t">
            <h2 id="rows-t">항목별 비교</h2>
            <div className="table-wrap">
              <table>
                <caption className="sr-only">같은 질문의 이전 답변과 이번 답변 비교</caption>
                <thead>
                  <tr>
                    <th>항목</th>
                    <th>이전</th>
                    <th>이번</th>
                    <th>변화</th>
                  </tr>
                </thead>
                <tbody>
                  {ROWS.map(([label, before, after, change]) => (
                    <tr key={label}>
                      <td>{label}</td>
                      <td>{before}</td>
                      <td>{after}</td>
                      <td>
                        <Chip kind="ok">{change}</Chip>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
          <section className="card col" aria-labelledby="tone-t">
            <h2 id="tone-t">목소리 톤 비교</h2>
            {/* TODO(F3 voice metrics, F7-2): pitch curve of the previous and the latest attempt with the stable band */}
            <Placeholder label="이전과 이번 톤 그래프" task="F7-2" className="chart" />
            <p className="sub">이전에는 높낮이가 크게 오르내렸는데, 이번에는 대부분 안정 구간 안에서 말했어요.</p>
          </section>
        </div>
        <div className="cols">
          <section className="card col" aria-labelledby="good-t">
            <h2 id="good-t">이렇게 나아졌어요</h2>
            <ul className="checks">
              <li>개선 결과를 수치로 말해서 답변이 완성됐어요.</li>
              <li>목소리가 커지고 발음이 또렷해졌어요.</li>
              <li>습관어가 눈에 띄게 줄었어요.</li>
            </ul>
          </section>
          <section className="card col" aria-labelledby="more-t">
            <h2 id="more-t">조금 더 다듬어 봐요</h2>
            <ul className="dots">
              <li>첫 문장에 결론을 먼저 말하면 더 좋아요.</li>
            </ul>
            <a className="btn-primary self-start" href={to('practice')}>
              이 질문 다시 연습하기
            </a>
          </section>
        </div>
      </main>
    </>
  )
}
