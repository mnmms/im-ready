import { useEffect, useState, type KeyboardEvent } from 'react'
import { redactResume } from '../api/client'
import type { Job } from '../api/types'
import { Chip, Gnb, PageTitle } from '../components/Layout'
import { to } from '../router'
import { draftReady, errorMessage, updateDraft, useSession, type PostingSource } from '../session'
import { preloadModels } from '../vision/observer'

const JOBS: { id: Job; name: string; desc: string }[] = [
  { id: 'ai_engineer', name: 'AI 엔지니어', desc: '모델 개발·서빙, LLM 활용' },
  { id: 'data_scientist', name: '데이터 사이언티스트', desc: '분석·실험 설계, 통계 모델링' },
]

const TABS: PostingSource[] = ['wanted', 'text']

// PDF picker that looks like a button; the input itself stays focusable for the keyboard
function PdfButton({ label, disabled, onFile }: { label: string; disabled: boolean; onFile: (f: File | undefined) => void }) {
  return (
    <label className="btn self-start file-btn">
      {label}
      <input
        type="file"
        className="sr-only"
        accept="application/pdf,.pdf"
        aria-label="PDF 파일"
        disabled={disabled}
        onChange={(e) => {
          onFile(e.target.files?.[0])
          e.target.value = '' // picking the same file again still uploads
        }}
      />
    </label>
  )
}

export default function Upload() {
  const { draft } = useSession()
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  // The interview starts here, so the gaze/posture models load now while the documents are filled in (F10-2)
  useEffect(preloadModels, [])

  // POST /resumes/redact: personal details are replaced before the user checks the text (API.md 7-1)
  async function upload(file: File | undefined) {
    if (!file) return
    setBusy(true)
    setError('')
    updateDraft({ fileName: file.name })
    try {
      const res = await redactResume(file)
      updateDraft({ redacted: res, resumeText: res.text })
    } catch (e) {
      updateDraft({ redacted: null, resumeText: '' })
      setError(errorMessage(e))
    } finally {
      setBusy(false)
    }
  }

  // roving tabindex: arrow keys move between the two tabs and select the one that gets focus
  function onTabKey(e: KeyboardEvent) {
    if (e.key !== 'ArrowLeft' && e.key !== 'ArrowRight') return
    e.preventDefault()
    const next = TABS[(TABS.indexOf(draft.postingSource) + 1) % TABS.length]
    updateDraft({ postingSource: next })
    document.getElementById(`tab-${next}`)?.focus()
  }

  const r = draft.redacted
  const canNext = draftReady(draft) && !busy
  return (
    <div className="screen">
      <Gnb active="interview" />
      <main className="container">
        <PageTitle
          className="none"
          title="서류를 올리면, 나에게 맞춘 면접이 시작돼요"
          lead="이력서와 지원할 채용공고를 함께 분석해서, 공고의 자격요건과 내 경험을 잇는 질문을 만들어요."
        />
        <div className="cols fit-row fit">
          <div className="col fit-col">
            <div className="card none">
              <fieldset>
                <legend>지원 직무</legend>
                <div className="row">
                  {JOBS.map((j) => (
                    <label key={j.id} className="choice">
                      <span className="choice-title">
                        <input type="radio" name="job" checked={draft.job === j.id} onChange={() => updateDraft({ job: j.id })} />
                        {j.name}
                      </span>
                      <span className="sub">{j.desc}</span>
                    </label>
                  ))}
                </div>
              </fieldset>
            </div>
            <section className="card fill" aria-labelledby="cv-t">
              <div className="row-between">
                <h2 id="cv-t">이력서</h2>
                <Chip>텍스트 PDF만</Chip>
              </div>
              {busy && <p role="status">{draft.fileName}에서 텍스트를 읽고 있어요.</p>}
              {!busy && !r && (
                <div className="inset fill center-y">
                  <strong>이력서 PDF를 올려 주세요</strong>
                  <span className="sub">글자를 읽을 수 있는 PDF만 돼요. 이메일·전화번호 같은 개인정보는 지운 뒤 보여드려요.</span>
                  <PdfButton label="PDF 파일 올리기" disabled={busy} onFile={upload} />
                </div>
              )}
              {!busy && r && (
                <>
                  <div className="inset">
                    <strong>{draft.fileName}</strong>
                    <span className="chips">
                      <Chip kind="ok">개인정보 {r.removed.length}개 지움</Chip>
                      <Chip>글자 {draft.resumeText.length.toLocaleString()}자</Chip>
                      {r.truncated && <Chip kind="warn">길어서 뒷부분 잘림</Chip>}
                    </span>
                    {r.removed.length > 0 && (
                      <ul className="dots sub" aria-label="지운 개인정보">
                        {r.removed.map((x, i) => (
                          <li key={i}>
                            {/* the value is not kept over a reload (session.ts) */}
                            {x.value ? `${x.type}: ${x.value}` : x.type}
                          </li>
                        ))}
                      </ul>
                    )}
                  </div>
                  <label className="field fill">
                    AI로 보낼 이력서 텍스트
                    <span className="sub">남은 개인정보(이름 등)가 없는지 확인하고 고쳐 주세요.</span>
                    <textarea
                      className="fill"
                      value={draft.resumeText}
                      onChange={(e) => updateDraft({ resumeText: e.target.value })}
                    />
                  </label>
                  <PdfButton label="다른 파일로 바꾸기" disabled={busy} onFile={upload} />
                </>
              )}
              {error && (
                <p role="alert" className="error">
                  {error}
                </p>
              )}
            </section>
          </div>
          <section className="card col" aria-labelledby="jp-t">
            <h2 id="jp-t">채용공고</h2>
            <div role="tablist" aria-label="공고 입력 방식" className="tabs" onKeyDown={onTabKey}>
              <button
                type="button"
                role="tab"
                id="tab-wanted"
                aria-controls="panel-wanted"
                aria-selected={draft.postingSource === 'wanted'}
                tabIndex={draft.postingSource === 'wanted' ? 0 : -1}
                onClick={() => updateDraft({ postingSource: 'wanted' })}
              >
                원티드 링크
              </button>
              <button
                type="button"
                role="tab"
                id="tab-text"
                aria-controls="panel-text"
                aria-selected={draft.postingSource === 'text'}
                tabIndex={draft.postingSource === 'text' ? 0 : -1}
                onClick={() => updateDraft({ postingSource: 'text' })}
              >
                텍스트 붙여넣기
              </button>
            </div>
            <div role="tabpanel" id="panel-wanted" aria-labelledby="tab-wanted" hidden={draft.postingSource !== 'wanted'}>
              <label className="field">
                원티드 공고 링크 또는 공고 번호
                <input
                  type="url"
                  value={draft.postingId}
                  onChange={(e) => updateDraft({ postingId: e.target.value })}
                  placeholder="https://www.wanted.co.kr/wd/12345"
                />
              </label>
            </div>
            <div role="tabpanel" id="panel-text" aria-labelledby="tab-text" hidden={draft.postingSource !== 'text'} className="fill-panel">
              <label className="field fill">
                공고 내용
                <textarea className="fill" value={draft.postingText} onChange={(e) => updateDraft({ postingText: e.target.value })} placeholder="채용공고 본문을 붙여넣어 주세요" />
              </label>
            </div>
            {/* TODO(F1-3): show the structured posting (requirements, preferred) here once an API returns it before POST /sessions */}
            {draft.postingSource === 'wanted' && (
              <div className="inset fill center-y">
                <strong>공고는 면접 준비 단계에서 분석해요</strong>
                <span className="sub">원티드에서 공고를 불러와 자격요건과 우대사항을 찾고, 내 경험과 이어지는 질문을 만들어요.</span>
              </div>
            )}
            <p className="sub">원티드에서 찾을 수 없는 공고는 &quot;텍스트 붙여넣기&quot;로 넣어 주세요.</p>
          </section>
        </div>
        <div className="row-between none">
          <p className="note">
            이력서 원본 파일은 저장하지 않아요. 질문과 평가에 필요한 경력·기술 요약만 내 기록에 남아요. 분석을 위해 확인한
            이력서·공고 텍스트가 AI 모델(OpenAI)로 전송돼요.
          </p>
          <button type="button" className="btn-primary" disabled={!canNext} onClick={() => (location.hash = to('setup'))}>
            면접 설정으로
          </button>
        </div>
      </main>
    </div>
  )
}
