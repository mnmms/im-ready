import type { VisionSummary } from '../vision/features'
import type { AnswerSaved, CreateSessionInput, ResumeRedacted, SessionCreated } from './types'

// shortcut: fixed mock questions until F1-4 generates them; ids follow backend/app/rubric/ai_engineer.toml
const QUESTIONS = [
  { id: 'q1', competency_id: 'problem_solving', text: '가상 프로젝트에서 장애 원인을 찾아 해결했던 경험을 말씀해 주세요.' },
  { id: 'q2', competency_id: 'collaboration', text: '팀원과 의견이 달랐을 때 어떻게 합의했는지 말씀해 주세요.' },
  { id: 'q3', competency_id: 'model_development', text: '모델 성능을 높이려고 실험을 설계하고 개선했던 경험을 말씀해 주세요.' },
  { id: 'q4', competency_id: 'data_handling', text: '데이터 품질 문제를 발견하고 개선했던 경험을 말씀해 주세요.' },
  { id: 'q5', competency_id: 'deployment_operation', text: '만든 모델을 서비스에 적용하고 운영하며 평가했던 경험을 말씀해 주세요.' },
]

export function mockCreateSession(input: CreateSessionInput): SessionCreated {
  return { session_id: 's_mock', job: input.job, persona: input.persona, mode: input.mode, questions: QUESTIONS }
}

// The other fields stay empty until their screens use them (F4-2); the vision is the one this answer measured
export function mockAnswer(vision: VisionSummary | null): AnswerSaved {
  return {
    answer_id: 'a_mock', attempt: 1, rubric_version: 'v1', attempted_at: new Date().toISOString(),
    transcript: null, metrics: null, evaluation: null, vision, feedback: null,
  }
}

export function mockRedactResume(): ResumeRedacted {
  return {
    text: '가상 이력서\n연락처: [이메일]\n경력: 가상회사 AI 엔지니어 2022.03-현재, RAG 기반 사내 검색 개발\n기술: Python, PyTorch, LangChain',
    removed: [{ type: '이메일', value: 'user@example.com' }],
    truncated: false,
  }
}
