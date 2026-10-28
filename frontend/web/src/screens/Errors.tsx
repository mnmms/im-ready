import { Chip, Gnb, PageTitle } from '../components/Layout'
import { to } from '../router'

// Design reference for the failure states in docs/PRD.md 4번 (예외·실패 분기). Each screen shows its own state where it happens.
// TODO(F1-5, F2-3, F4-2): render these inline from the screen that hits the error instead of this gallery
const ERRORS = [
  ['공고', '공고를 불러오지 못했어요', '공고가 마감됐거나 링크가 맞지 않을 수 있어요. 공고 내용을 복사해 붙여넣어 주세요.', '텍스트로 붙여넣기', 'upload'],
  ['준비', '마이크를 쓸 수 없어요', '브라우저 주소창 왼쪽 자물쇠 아이콘 → 마이크 → 허용을 누른 뒤 새로고침해 주세요.', '다시 확인', 'prepare'],
  ['답변', '답변이 들리지 않았어요', '녹음된 말이 거의 없어요. 마이크 가까이에서 다시 답변해 주세요. 이번 시도는 횟수에 넣지 않아요.', '다시 답변', 'practice'],
  ['전사', '답변을 글로 옮기지 못했어요', '잠시 연결이 불안정했어요. 녹음은 남아 있으니 다시 시도해 주세요.', '다시 시도', 'practice'],
  ['질문 듣기', '질문 음성을 불러오지 못했어요', '질문을 글로 보여드릴게요. 읽고 바로 답변을 시작해도 돼요.', '글로 보고 답변', 'practice'],
  ['평가', '피드백을 만들지 못했어요', '답변은 저장됐어요. 다시 시도해도 안 되면 잠시 뒤 면접 기록에서 확인해 주세요.', '다시 시도', 'practice/feedback'],
  ['연습 한도', '이 질문은 5번 모두 연습했어요', '질문 리포트에서 변화를 확인하거나 다른 질문을 골라 보세요.', '질문 리포트 보기', 'practice/report'],
]

export default function Errors() {
  return (
    <>
      <Gnb />
      <main className="container">
        <PageTitle title="이럴 땐 이렇게 안내해요" />
        <ul className="grid" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(320px, 1fr))', gap: 24 }}>
          {ERRORS.map(([stage, title, body, action, route]) => (
            <li key={title} className="card" role="alert">
              <span>
                <Chip kind="err">{stage}</Chip>
              </span>
              <h2>{title}</h2>
              <p className="sub">{body}</p>
              <a className="btn" href={to(route)} style={{ alignSelf: 'flex-start' }}>
                {action}
              </a>
            </li>
          ))}
        </ul>
      </main>
    </>
  )
}
