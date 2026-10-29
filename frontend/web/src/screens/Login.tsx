import { useState, type FormEvent } from 'react'
import { Gnb, PageTitle } from '../components/Layout'
import { to } from '../router'

export default function Login() {
  const [error] = useState('') // TODO(F7-1): show the server's login failure message here
  function submit(e: FormEvent) {
    e.preventDefault()
    // TODO(F7-1): replace the temporary token with a real login request
    location.hash = to('upload')
  }
  const invalid = error ? { 'aria-invalid': true, 'aria-describedby': 'login-error' } : {}
  return (
    <div className="screen">
      <Gnb minimal />
      <main className="container narrow">
        <PageTitle title="면접 연습을 이어서 시작해요" lead="로그인하면 지난 면접 기록과 역량 변화를 이어서 볼 수 있어요." />
        <section className="card" aria-label="로그인">
          <form className="stack" onSubmit={submit}>
            <label className="field">
              아이디
              <input type="text" autoComplete="username" placeholder="아이디" {...invalid} />
            </label>
            <label className="field">
              비밀번호
              <input type="password" autoComplete="current-password" placeholder="비밀번호" {...invalid} />
            </label>
            {error && (
              <p id="login-error" role="alert" className="error">
                {error}
              </p>
            )}
            <button type="submit" className="btn-primary">
              로그인
            </button>
          </form>
          <p className="note">회원가입 없이 계정 1개로 운영해요. 로그인하지 않으면 기록이 저장되지 않아요.</p>
        </section>
      </main>
    </div>
  )
}
