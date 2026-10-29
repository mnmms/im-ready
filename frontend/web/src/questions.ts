import { competencyName } from './competencies'
import { QUESTIONS } from './screens/sample'
import { useSession } from './session'

export interface ShownQuestion {
  id: string
  competency: string
  text: string
}

// The session's questions; the canvas sample when the screen is opened without going through the preparation steps
export function useQuestions() {
  const { session, index } = useSession()
  const questions: ShownQuestion[] = session
    ? session.questions.map((q) => ({ id: q.id, competency: competencyName(q.competency_id), text: q.text }))
    : QUESTIONS.map((q, i) => ({ id: `sample-${i + 1}`, competency: q.competency, text: q.text }))
  const i = Math.min(index, questions.length - 1)
  return { session, questions, index: i, question: questions[i] }
}
