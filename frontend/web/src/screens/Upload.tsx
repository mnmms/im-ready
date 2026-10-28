import { useState } from 'react'
import { Chip, Gnb, PageTitle } from '../components/Layout'
import { to } from '../router'

const JOBS = [
  { id: 'ai_engineer', name: 'AI 엔지니어', desc: '모델 개발·서빙, LLM 활용' },
  { id: 'data_scientist', name: '데이터 사이언티스트', desc: '분석·실험 설계, 통계 모델링' },
]

export default function Upload() {
  const [tab, setTab] = useState<'link' | 'text'>('link')
  return (
    <>
      <Gnb active="interview" />
      <main className="container">
        <PageTitle
          title="서류를 올리면, 나에게 맞춘 면접이 시작돼요"
          lead="이력서와 지원할 채용공고를 함께 분석해서, 공고의 자격요건과 내 경험을 잇는 질문을 만들어요."
        />
        <section className="card" aria-labelledby="job-t">
          <h2 id="job-t">지원 직무</h2>
          <div className="row">
            {JOBS.map((j, i) => (
              <label key={j.id} className="choice">
                <span className="choice-title">
                  <input type="radio" name="job" defaultChecked={i === 0} />
                  {j.name}
                </span>
                <span className="sub">{j.desc}</span>
              </label>
            ))}
          </div>
        </section>
        <div className="cols" style={{ alignItems: 'stretch' }}>
          {/* TODO(F1-5): PDF drop zone, POST /resumes/redact, show extracted skills */}
          <section className="card col" aria-labelledby="cv-t">
            <div className="row-between">
              <h2 id="cv-t">이력서</h2>
              <Chip>텍스트 PDF만</Chip>
            </div>
            <div className="inset">
              <strong>이력서_AI엔지니어_신입.pdf</strong>
              <span className="sub">1페이지 · 글자 2,140자 추출</span>
              <span>
                <Chip kind="ok">분석 완료</Chip>
              </span>
            </div>
            <div className="stack-sm">
              <span className="sub">이력서에서 찾은 경험·기술</span>
              <div className="chips">
                {['Python', 'PyTorch', '감성 분류', 'RAG', 'LangChain', '컴퓨터공학 졸업'].map((s) => (
                  <Chip key={s} kind="primary">
                    {s}
                  </Chip>
                ))}
              </div>
            </div>
            <button type="button" className="btn" style={{ alignSelf: 'flex-start' }}>
              다른 파일로 바꾸기
            </button>
          </section>
          {/* TODO(F1-5): Wanted lookup by URL/ID, fall back to pasted text, show structured requirements */}
          <section className="card col" aria-labelledby="jp-t">
            <h2 id="jp-t">채용공고</h2>
            <div role="tablist" aria-label="공고 입력 방식" className="tabs">
              <button type="button" role="tab" aria-selected={tab === 'link'} onClick={() => setTab('link')}>
                원티드 링크
              </button>
              <button type="button" role="tab" aria-selected={tab === 'text'} onClick={() => setTab('text')}>
                텍스트 붙여넣기
              </button>
            </div>
            {tab === 'link' ? (
              <label className="field">
                원티드 공고 링크 또는 공고 번호
                <span className="row" style={{ flexWrap: 'nowrap' }}>
                  <input type="url" defaultValue="https://www.wanted.co.kr/wd/000000" style={{ flex: 1 }} />
                  <button type="button" className="btn">
                    불러오기
                  </button>
                </span>
              </label>
            ) : (
              <label className="field">
                공고 내용
                <textarea placeholder="채용공고 본문을 붙여넣어 주세요" />
              </label>
            )}
            <div className="inset">
              <strong>가상 공고 · AI 엔지니어 (신입)</strong>
              <span className="sub">자격요건 4개 · 우대사항 2개를 찾았어요</span>
              <ul className="dots sub">
                <li>Python·PyTorch 기반 모델 개발 경험</li>
                <li>데이터 전처리·정제 경험</li>
                <li>모델 성능 개선 경험</li>
                <li>동료와 원활한 협업</li>
              </ul>
            </div>
            <p className="sub">원티드에서 찾을 수 없는 공고는 &quot;텍스트 붙여넣기&quot;로 넣어 주세요.</p>
          </section>
        </div>
        <div className="row-between">
          <p className="note">
            이력서 원본 파일은 저장하지 않아요. 질문과 평가에 필요한 경력·기술 요약만 내 기록에 남아요. 분석을 위해
            이력서·공고 텍스트가 AI 모델(OpenAI)로 전송돼요.
          </p>
          <a className="btn-primary" href={to('setup')}>
            다음: 면접 설정 →
          </a>
        </div>
      </main>
    </>
  )
}
