import { useState } from 'react'
import type { SessionCreated } from './api/types'
import Interview from './Interview'
import Setup from './Setup'

export default function App() {
  const [session, setSession] = useState<SessionCreated | null>(null)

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
        {session ? (
          <>
            <h1>면접 질문</h1>
            <Interview session={session} />
          </>
        ) : (
          <Setup onCreated={setSession} />
        )}
      </main>
    </>
  )
}
