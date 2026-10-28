import { useState } from 'react'
import { createSession, redactResume } from './api/client'
import type { Job, Mode, ResumeRedacted, SessionCreated } from './api/types'

// Same limits as POST /sessions (API.md section 1)
const MIN_RESUME_CHARS = 20

const JOBS: { value: Job; label: string; desc: string }[] = [
  { value: 'ai_engineer', label: 'AI 엔지니어', desc: '모델 개발·서빙, LLM 활용' },
  { value: 'data_scientist', label: '데이터 사이언티스트', desc: '분석·실험 설계, 통계 모델링' },
]

const MODES: { value: Mode; label: string; desc: string }[] = [
  { value: 'practice', label: '연습용', desc: '예상 질문 5개를 순서대로 진행하고, 답변마다 피드백을 받아요.' },
  { value: 'real', label: '실전용', desc: '실제 면접처럼 질문 5개를 이어서 끝까지 진행하고, 마지막에 종합 리포트를 받아요.' },
]

type PostingSource = 'wanted' | 'text'

export default function Setup({ onCreated }: { onCreated: (session: SessionCreated) => void }) {
  const [step, setStep] = useState<'upload' | 'settings'>('upload')
  const [job, setJob] = useState<Job>('ai_engineer')
  const [fileName, setFileName] = useState('')
  const [redacted, setRedacted] = useState<ResumeRedacted | null>(null)
  const [resumeText, setResumeText] = useState('')
  const [postingSource, setPostingSource] = useState<PostingSource>('wanted')
  const [postingId, setPostingId] = useState('')
  const [postingText, setPostingText] = useState('')
  const [mode, setMode] = useState<Mode>('practice')
  const [busy, setBusy] = useState<'' | 'redact' | 'session'>('')
  const [error, setError] = useState('')

  async function upload(file: File | undefined) {
    if (!file) return
    setBusy('redact')
    setError('')
    setFileName(file.name)
    try {
      const res = await redactResume(file)
      setRedacted(res)
      setResumeText(res.text)
    } catch (e) {
      setRedacted(null)
      setResumeText('')
      setError(e instanceof Error ? e.message : '요청에 실패했습니다.')
    } finally {
      setBusy('')
    }
  }

  async function start() {
    setBusy('session')
    setError('')
    try {
      onCreated(
        await createSession({
          resumeText,
          job,
          // shortcut: persona fixed until the persona selection screen (F6-2)
          persona: 'friendly',
          mode,
          jobPostingId: postingSource === 'wanted' ? postingId.trim() : undefined,
          jobPostingText: postingSource === 'text' ? postingText.trim() : undefined,
        }),
      )
    } catch (e) {
      setError(e instanceof Error ? e.message : '요청에 실패했습니다.')
    } finally {
      setBusy('')
    }
  }

  const posting = postingSource === 'wanted' ? postingId.trim() : postingText.trim()
  const canNext = resumeText.trim().length >= MIN_RESUME_CHARS && posting !== '' && !busy
  const errorAlert = error && (
    <p role="alert" className="error">
      {error}
    </p>
  )

  if (step === 'settings') {
    const jobLabel = JOBS.find((j) => j.value === job)?.label
    const modeLabel = MODES.find((m) => m.value === mode)?.label
    return (
      <>
        <h1>어떤 면접을 볼까요?</h1>
        <fieldset className="card">
          <legend>면접 모드</legend>
          <div className="choices">
            {MODES.map((m) => (
              <label key={m.value} className="choice">
                <input type="radio" name="mode" value={m.value} checked={mode === m.value} onChange={() => setMode(m.value)} />
                <strong>{m.label}</strong>
                <span>{m.desc}</span>
              </label>
            ))}
          </div>
        </fieldset>
        <section className="card" aria-labelledby="flow-title">
          <h2 id="flow-title">진행 방식</h2>
          <ul>
            <li>질문은 음성으로 들려주고 화면에도 글로 보여줘요.</li>
            <li>답변은 종료 버튼을 누르거나, 2분이 지나거나, 10초 동안 말이 없으면 끝나요.</li>
          </ul>
        </section>
        <section className="card" aria-labelledby="summary-title">
          <h2 id="summary-title">면접 요약</h2>
          <dl className="summary">
            <dt>지원 직무</dt>
            <dd>{jobLabel}</dd>
            <dt>모드</dt>
            <dd>{modeLabel}</dd>
            <dt>질문</dt>
            <dd>예상 질문 5개</dd>
            <dt>서류</dt>
            <dd>이력서 1건 · 공고 1건</dd>
          </dl>
        </section>
        <div className="actions">
          <button type="button" className="btn-primary" onClick={start} disabled={!!busy}>
            {busy === 'session' ? '질문 만드는 중…' : '면접 시작'}
          </button>
          <button type="button" className="btn-secondary" onClick={() => {
            setError('')
            setStep('upload')
          }} disabled={!!busy}>
            서류 다시 올리기
          </button>
        </div>
        {busy === 'session' && <p role="status">이력서와 공고를 분석해 질문을 만들고 있어요. 10초 넘게 걸릴 수 있어요.</p>}
        {errorAlert}
      </>
    )
  }

  return (
    <>
      <h1>서류를 올리면, 나에게 맞춘 면접이 시작돼요</h1>
      <p className="sub">이력서와 지원할 채용공고를 함께 분석해서, 공고의 자격요건과 내 경험을 잇는 질문을 만들어요.</p>

      <fieldset className="card">
        <legend>지원 직무</legend>
        <div className="choices">
          {JOBS.map((j) => (
            <label key={j.value} className="choice">
              <input type="radio" name="job" value={j.value} checked={job === j.value} onChange={() => setJob(j.value)} />
              <strong>{j.label}</strong>
              <span>{j.desc}</span>
            </label>
          ))}
        </div>
      </fieldset>

      <section className="card" aria-labelledby="resume-title">
        <h2 id="resume-title">이력서 (텍스트 PDF만)</h2>
        <label className="field">
          PDF 파일
          <input type="file" accept="application/pdf,.pdf" onChange={(e) => upload(e.target.files?.[0])} disabled={!!busy} />
        </label>
        {busy === 'redact' && <p role="status">{fileName}에서 텍스트를 읽고 있어요.</p>}
        {redacted && (
          <>
            <p>
              개인정보 {redacted.removed.length}개를 지웠어요. AI로 보내기 전에 남은 개인정보가 없는지 확인하고 고쳐 주세요.
            </p>
            {redacted.removed.length > 0 && (
              <ul className="removed" aria-label="지운 개인정보">
                {redacted.removed.map((r, i) => (
                  <li key={i}>
                    {r.type}: {r.value}
                  </li>
                ))}
              </ul>
            )}
            {redacted.truncated && <p>이력서가 길어 뒷부분은 잘렸습니다.</p>}
            <label className="field">
              AI로 보낼 이력서 텍스트
              <textarea rows={10} value={resumeText} onChange={(e) => setResumeText(e.target.value)} />
            </label>
          </>
        )}
      </section>

      <fieldset className="card">
        <legend>채용공고</legend>
        <div className="tabs">
          <label>
            <input type="radio" name="posting" checked={postingSource === 'wanted'} onChange={() => setPostingSource('wanted')} />
            원티드 링크
          </label>
          <label>
            <input type="radio" name="posting" checked={postingSource === 'text'} onChange={() => setPostingSource('text')} />
            텍스트 붙여넣기
          </label>
        </div>
        {postingSource === 'wanted' ? (
          <label className="field">
            원티드 공고 링크 또는 공고 번호
            <input type="text" value={postingId} onChange={(e) => setPostingId(e.target.value)} placeholder="https://www.wanted.co.kr/wd/12345" />
          </label>
        ) : (
          <label className="field">
            공고 내용
            <textarea rows={8} value={postingText} onChange={(e) => setPostingText(e.target.value)} />
          </label>
        )}
        <p className="sub">원티드에서 찾을 수 없는 공고는 "텍스트 붙여넣기"로 넣어 주세요.</p>
      </fieldset>

      <p className="sub">
        이력서 원본 파일은 저장하지 않아요. 질문과 평가에 필요한 경력·기술 요약만 내 기록에 남아요. 분석을 위해 확인한 이력서·공고 텍스트가 AI 모델(OpenAI)로 전송돼요.
      </p>
      <button type="button" className="btn-primary" onClick={() => {
          setError('')
          setStep('settings')
        }} disabled={!canNext}>
        다음: 면접 설정
      </button>
      {errorAlert}
    </>
  )
}
