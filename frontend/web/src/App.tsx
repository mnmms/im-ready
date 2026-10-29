import { useRef, useState } from 'react'
import { createSession } from './api/client'
import type { CreateSessionInput, SessionCreated } from './api/types'
import Interview from './Interview'
import Ready from './Ready'
import Setup from './Setup'

export default function App() {
  const [input, setInput] = useState<CreateSessionInput | null>(null)
  const [session, setSession] = useState<SessionCreated | null>(null)
  const [error, setError] = useState('')
  const [started, setStarted] = useState(false)
  const request = useRef(0)

  // Start POST /sessions when the ready routine opens, so its 10-20 s run behind the routine
  function prepare(next: CreateSessionInput) {
    const id = ++request.current
    setInput(next)
    setSession(null)
    setError('')
    createSession(next).then(
      (s) => id === request.current && setSession(s),
      (e) => id === request.current && setError(e instanceof Error ? e.message : '요청에 실패했습니다.'),
    )
  }

  function back() {
    request.current++ // drop a request still running
    setInput(null)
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
        {started && session ? (
          <>
            <h1>면접 질문</h1>
            <Interview session={session} />
          </>
        ) : (
          <>
            {/* kept mounted so going back keeps the entered documents */}
            <div hidden={!!input}>
              <Setup onNext={prepare} />
            </div>
            {input && (
              <Ready
                input={input}
                session={session}
                error={error}
                onRetry={() => prepare(input)}
                onBack={back}
                onStart={() => setStarted(true)}
              />
            )}
          </>
        )}
      </main>
    </>
  )
}
