import { useState } from 'react'
import { createSession } from './api/client'
import type { CreateSessionInput, SessionCreated } from './api/types'
import Interview from './Interview'

// Fixed fake input until the real setup screen (F1-5)
const MOCK_INPUT: CreateSessionInput = {
  resume: new File(['%PDF-'], 'mock.pdf', { type: 'application/pdf' }),
  job: 'ai_engineer',
  persona: 'friendly',
  mode: 'practice',
  jobPostingText: '가상 공고: AI 엔지니어',
}

export default function App() {
  const [session, setSession] = useState<SessionCreated | null>(null)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)

  async function start() {
    setLoading(true)
    setError('')
    try {
      setSession(await createSession(MOCK_INPUT))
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
        {session ? (
          <Interview session={session} />
        ) : (
          <>
            <button type="button" className="btn-primary" onClick={start} disabled={loading}>
              {loading ? '세션 만드는 중…' : '세션 시작'}
            </button>
            {loading && <p role="status">질문을 만들고 있습니다. 10초 넘게 걸릴 수 있습니다.</p>}
            {error && (
              <p role="alert" className="error">
                {error}
              </p>
            )}
          </>
        )}
      </main>
    </>
  )
}
