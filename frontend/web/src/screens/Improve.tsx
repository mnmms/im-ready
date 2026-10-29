import { Chip, Gnb, PageTitle, Placeholder } from '../components/Layout'
import { to } from '../router'
import { restartPractice } from '../session'

// TODO(F4-2, F7-2): rows come from comparing the first and the latest attempt of the same question
const ROWS = [
  ['STAR 구조', '결과(R) 없음', '상황 → 과제 → 행동 → 결과', '완성'],
  ['근거 수치', '없음', '정확도 71% → 84%', '추가'],
  ['말 속도', '분당 165단어, 빠름', '분당 138단어, 적당', '나아짐'],
  ['멈춤 · 가장 긴 멈춤', '7회 · 4.8초', '3회 · 1.6초', '3.2초 짧아짐'],
  ['습관어', '음 5 · 어 2', '음 1', '6회 줄음'],
  ['톤 변동', '5.8반음', '3.2반음', '안정됨'],
  ['시선 정면 응시', '64%', '86%', '나아짐'],
]

export default function Improve() {
  return (
    <div className="screen">
      <Gnb active="improve" />
      <main className="container">
        <PageTitle className="none" title="연습 개선 결과" lead="같은 질문의 이전 답변과 이번 답변을 비교해요." />
        <div className="fit-row fit">
          <div className="fit-col flex-7">
            <section className="card none" aria-labelledby="cmp-t">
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
            <section className="card fill" aria-labelledby="rows-t">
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
          </div>
          <div className="fit-col flex-5">
            <section className="card fill" aria-labelledby="vol-t">
              <h2 id="vol-t">목소리 크기 흐름 비교</h2>
              {/* TODO(F7-2): metrics.volume.segments_db of the first and the latest attempt */}
              <Placeholder label="이전과 이번 음량 5구간 그래프" task="F7-2" className="chart fill" />
              <p className="sub">
                답변 안에서의 크기 변화예요. 이전에는 끝으로 갈수록 작아졌는데(−4.1dB), 이번에는 끝까지 비슷하게
                유지했어요(−0.8dB).
              </p>
            </section>
            <section className="card none" aria-labelledby="good-t">
              <h2 id="good-t">이렇게 나아졌어요</h2>
              <ul className="checks">
                <li>개선 결과를 수치로 말해서 답변이 완성됐어요.</li>
                <li>답변 끝까지 목소리 크기를 유지했어요.</li>
                <li>습관어가 눈에 띄게 줄었어요.</li>
              </ul>
            </section>
            <section className="card none" aria-labelledby="more-t">
              <h2 id="more-t">조금 더 다듬어 봐요</h2>
              <ul className="dots">
                <li>첫 문장에 결론을 먼저 말하면 더 좋아요.</li>
              </ul>
              {/* Same-question practice depends on the question reuse rule (open); for now a new practice session starts */}
              <a className="btn-primary self-start" href={to('prepare/routine')} onClick={restartPractice}>
                이 질문 다시 연습하기
              </a>
            </section>
          </div>
        </div>
      </main>
    </div>
  )
}
