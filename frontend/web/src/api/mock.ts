import type { VisionSummary } from '../vision/features'
import type { AnswerResult, CreateSessionInput, QuestionReport, ResumeRedacted, SessionCreated } from './types'

// shortcut: fixed mock questions until F1-4 generates them; ids follow backend/app/rubric/ai_engineer.toml
const QUESTIONS = [
  { id: 'q1', competency_id: 'problem_solving', text: '가상 프로젝트에서 장애 원인을 찾아 해결했던 경험을 말씀해 주세요.' },
  { id: 'q2', competency_id: 'collaboration', text: '팀원과 의견이 달랐을 때 어떻게 합의했는지 말씀해 주세요.' },
  { id: 'q3', competency_id: 'model_development', text: '모델 성능을 높이려고 실험을 설계하고 개선했던 경험을 말씀해 주세요.' },
  { id: 'q4', competency_id: 'data_handling', text: '데이터 품질 문제를 발견하고 개선했던 경험을 말씀해 주세요.' },
  { id: 'q5', competency_id: 'deployment_operation', text: '만든 모델을 서비스에 적용하고 운영하며 평가했던 경험을 말씀해 주세요.' },
]

const mockAttempts = new Map<string, number>()

export function mockCreateSession(input: CreateSessionInput): SessionCreated {
  mockAttempts.clear()
  return { session_id: 's_mock', job: input.job, persona: input.persona, mode: input.mode, questions: QUESTIONS }
}

// shortcut: canned values that improve with each attempt so the comparison shows; the backend computes the real ones
// `vision` is the summary the answer measured, echoed back like the server does (F10-3)
export function mockAnswer(attempt: number, vision: VisionSummary | null = null): AnswerResult {
  const score = Math.min(5, attempt + 1)
  const rate = 170 - attempt * 8
  const fillers = Math.max(0, 7 - attempt)
  const star = { s: true, t: true, a: true, r: attempt > 1 }
  return {
    answer_id: `a_mock_${attempt}`,
    attempt,
    rubric_version: 'mock',
    attempted_at: '2026-10-30T09:00:00+09:00',
    transcript: { text: '가상 프로젝트에서 응답이 느려지는 장애가 있었고, 로그를 나눠 보니 캐시 만료가 원인이었습니다.' },
    metrics: {
      speech_rate_wpm: rate,
      pauses: { count: 6 - Math.min(attempt, 5), total_sec: 8 - attempt, max_sec: 3 },
      filler_words: { count: fillers, items: fillers ? { 음: fillers } : {} },
      volume: { segments_db: [0, 0, 0, 0, 0], std_db: 2.1, trend_db: -0.8 },
      tone: { f0_median_hz: 180, f0_std_semitone: 3.2, flag: null },
      tremor: { jitter_pct: 1.2, shimmer_pct: 8, flag: attempt === 1 ? 'high' : null },
    },
    evaluation: {
      star,
      competency: {
        competency_id: 'problem_solving',
        score,
        evidence: ['로그를 나눠 보니 캐시 만료가 원인이었습니다.'],
        comment: '원인을 찾은 과정은 구체적이에요. 조치 뒤 달라진 결과를 수치로 보여 주면 다음 단계로 올라가요.',
      },
    },
    vision,
    feedback: {
      strengths: ['"로그를 나눠 보니 캐시 만료가 원인이었습니다." 원인을 데이터로 확인한 과정을 분명히 밝혔어요.'],
      improvements: ['조치 뒤 응답 시간이 얼마나 달라졌는지가 빠져 있어요.'],
      guide: '캐시를 고친 뒤 달라진 응답 시간을 덧붙여 보세요.',
      previous_attempt:
        attempt > 1
          ? {
              attempt: attempt - 1,
              score: Math.min(5, attempt),
              star: { ...star, r: attempt > 2 },
              speech_rate_wpm: rate + 8,
              filler_count: Math.max(0, 8 - attempt),
              summary: '지난 가이드대로 조치 결과를 넣었어요.',
            }
          : null,
    },
  }
}

export function mockSubmitAnswer(questionId: string, vision: VisionSummary | null = null): AnswerResult {
  const attempt = (mockAttempts.get(questionId) ?? 0) + 1
  mockAttempts.set(questionId, attempt)
  return mockAnswer(attempt, vision)
}

export function mockQuestionReport(questionId: string, attempts = mockAttempts.get(questionId) ?? 1): QuestionReport {
  const answers = Array.from({ length: attempts }, (_, i) => mockAnswer(i + 1))
  return {
    question_id: questionId,
    attempts_count: attempts,
    trend: answers.map((a) => ({
      attempt: a.attempt,
      attempted_at: a.attempted_at,
      score: a.evaluation.competency.score,
      star: a.evaluation.star,
      speech_rate_wpm: a.metrics.speech_rate_wpm,
      filler_count: a.metrics.filler_words.count,
      pause_total_sec: a.metrics.pauses.total_sec,
    })),
    weaknesses: { resolved: attempts > 1 ? ['결과'] : [], remaining: attempts > 1 ? [] : ['결과'] },
    summary: '시도를 거치며 조치 결과를 말하기 시작했어요.',
    practice: [{ point: '결과를 수치로 말하기', keep: '로그를 나눠 보니 캐시 만료가 원인이었습니다.', add: '고친 뒤 응답 시간이 [수치]로 줄었습니다.' }],
    last_feedback: answers[attempts - 1].feedback,
  }
}

export function mockRedactResume(): ResumeRedacted {
  return {
    text: '가상 이력서\n연락처: [이메일]\n경력: 가상회사 AI 엔지니어 2022.03-현재, RAG 기반 사내 검색 개발\n기술: Python, PyTorch, LangChain',
    removed: [{ type: '이메일', value: 'user@example.com' }],
    truncated: false,
  }
}
