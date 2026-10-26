import { useState } from 'react'
import { createSession } from './api/client'
import type { CreateSessionInput, Question } from './api/types'

// Fixed fake input until the real setup screen (F1-5)
const MOCK_INPUT: CreateSessionInput = {
  resume: new File(['%PDF-'], 'mock.pdf', { type: 'application/pdf' }),
  job: 'ai_engineer',
  persona: 'friendly',
  mode: 'practice',
  jobPostingText: '가상 공고: AI 엔지니어',
}

export default function App() {
  const [questions, setQuestions] = useState<Question[]>([])
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)

  async function start() {
    setLoading(true)
    setError('')
    try {
      setQuestions((await createSession(MOCK_INPUT)).questions)
    } catch (e) {
      setError(e instanceof Error ? e.message : '요청에 실패했습니다.')
    } finally {
      setLoading(false)
    }
  }

  return (
    <>
      <header className="gnb">
        <div className="container">
          <a className="logo" href="/">
            I&apos;m Ready
          </a>
          <nav aria-label="주요 메뉴">
            <a href="/" aria-current="page">
              모의 면접
            </a>
            <a href="#">면접 기록</a>
            <a href="#">개선 결과</a>
          </nav>
        </div>
      </header>
      <main className="container">
        <h1>면접 질문</h1>
        <button type="button" className="btn-primary" onClick={start} disabled={loading}>
          세션 시작
        </button>
        {error && (
          <p role="alert" className="error">
            {error}
          </p>
        )}
        {questions.length > 0 && (
          <ol className="questions" aria-label="질문 목록">
            {questions.map((q) => (
              <li key={q.id}>{q.text}</li>
            ))}
          </ol>
        )}
      </main>
    </>
  )
}
