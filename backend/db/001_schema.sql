-- i'm ready DB schema (F0-8) [제안]
--
-- 실행 방법 1: 저장소 루트에서 backend/db/apply_schema.py 실행 (.env에 SUPABASE_DB_URL 또는 SUPABASE_ACCESS_TOKEN 필요).
--   uv run python backend/db/apply_schema.py --dry-run
--   uv run python backend/db/apply_schema.py
-- 실행 방법 2: Supabase 대시보드 > SQL Editor > New query에 이 파일 전체를 붙여넣고 Run.
-- 여러 번 실행해도 되도록 create ... if not exists 로 썼다. 이미 있는 테이블은 건드리지 않는다.
-- 처음부터 다시 만들고 싶으면 맨 아래 "개발용 초기화"를 따로 실행한다.
--
-- 저장하지 않는 것: 이력서 원본 파일, 음성 원본 (docs/ARCHITECTURE.md, PRD 9번 [확정: 10.22]).
-- 개발 중에는 가상 데이터만 넣는다. service_role 키는 백엔드 .env에만 둔다 (프론트엔드에 넣지 않는다).
-- 평가 결과 저장 키 [확정: 10.26]: 사용자, 직무, 세션, 모드, 질문, 역량 ID, 시도 번호, 루브릭 버전, 시도 시각
--   -> attempts 테이블의 user_id, job, session_id, mode, question_id, competency_id, attempt_no, rubric_version, attempted_at

-- ---------------------------------------------------------------------------
-- 1. users: F7 전에는 임시 단일 user. F7에서 Supabase Auth 계정과 연결한다.
-- ---------------------------------------------------------------------------
create table if not exists public.users (
  id           uuid primary key default gen_random_uuid(),
  display_name text,
  auth_user_id uuid unique,               -- F7: auth.users.id 와 연결 (지금은 비워 둔다)
  created_at   timestamptz not null default now()
);

-- ---------------------------------------------------------------------------
-- 2. competencies: 직무별 평가 역량. 목록과 정의는 F1-1, BARS 앵커 원문은 F3-1(model-labs/rubric)에서 정한다.
--    역량 ID는 직무가 드러나게 짓는다 (예: ai_problem_solving). 아래는 비워 두고 F1-1 뒤에 채운다.
-- ---------------------------------------------------------------------------
create table if not exists public.competencies (
  id         text primary key,
  job        text not null check (job in ('ai_engineer', 'data_scientist')),
  name       text not null,
  definition text,
  created_at timestamptz not null default now()
);

-- ---------------------------------------------------------------------------
-- 3. weakness_tags: 회차 간 비교용 약점 항목 표준 키 (예: ai_problem_solving.result_quantified).
--    LLM이 회차마다 다르게 적지 않도록 목록에서만 고르게 한다. 목록은 F1-1, F3-1에서 확정한다.
-- ---------------------------------------------------------------------------
create table if not exists public.weakness_tags (
  id            text primary key,
  competency_id text not null references public.competencies (id),
  label         text not null,
  description   text
);

-- ---------------------------------------------------------------------------
-- 4. sessions: 면접 한 회차
-- ---------------------------------------------------------------------------
create table if not exists public.sessions (
  id                 uuid primary key default gen_random_uuid(),
  user_id            uuid not null references public.users (id),
  job                text not null check (job in ('ai_engineer', 'data_scientist')),
  mode               text not null check (mode in ('practice', 'real')),
  persona            text not null check (persona in ('friendly', 'strict')),
  resume_structured  jsonb,                 -- 구조화된 이력서 (원본 파일은 저장하지 않는다)
  posting_structured jsonb,                 -- 구조화된 채용공고
  posting_source     text check (posting_source in ('wanted', 'text')),
  rubric_version     text,
  status             text not null default 'in_progress' check (status in ('in_progress', 'ended')),
  end_reason         text check (end_reason in ('user_stop', 'time_limit', 'silence')),  -- 종료 조건 3가지 [확정: 10.26]
  started_at         timestamptz not null default now(),
  ended_at           timestamptz
);
create index if not exists sessions_user_job_idx on public.sessions (user_id, job, started_at desc);

-- ---------------------------------------------------------------------------
-- 5. questions: 세션당 질문 5개 [확정: 10.26]
-- ---------------------------------------------------------------------------
create table if not exists public.questions (
  id            uuid primary key default gen_random_uuid(),
  session_id    uuid not null references public.sessions (id) on delete cascade,
  position      smallint not null check (position between 1 and 5),
  competency_id text not null references public.competencies (id),
  text          text not null,
  unique (session_id, position)
);

-- ---------------------------------------------------------------------------
-- 6. attempts: 답변 시도. 핵심 테이블. 회차별 비교는 이 테이블로 한다.
--    연습 모드의 다시 말하기는 같은 question_id에 attempt_no를 올려 새 행으로 쌓는다 (질문당 5번 [확정: 10.26]).
--    user_id, job, mode는 비교 조회를 빠르게 하려고 sessions에서 복사해 둔다. 백엔드가 같은 값을 넣는다.
-- ---------------------------------------------------------------------------
create table if not exists public.attempts (
  id               uuid primary key default gen_random_uuid(),
  -- 저장 키
  user_id          uuid not null references public.users (id),
  job              text not null check (job in ('ai_engineer', 'data_scientist')),
  session_id       uuid not null references public.sessions (id) on delete cascade,
  mode             text not null check (mode in ('practice', 'real')),
  question_id      uuid not null references public.questions (id) on delete cascade,
  competency_id    text not null references public.competencies (id),
  attempt_no       smallint not null check (attempt_no >= 1),
  rubric_version   text not null,
  attempted_at     timestamptz not null default now(),
  -- 전사 (음성 원본 대신 남기는 것)
  transcript_text  text,
  transcript_words jsonb,                   -- [{ "word": "...", "start": 0.0, "end": 0.4 }] 지표를 다시 계산할 재료
  -- 음성 지표 원본값. 톤·떨림 필드가 [미정]이라 JSON으로 둔다.
  metrics          jsonb,                   -- { speech_rate_wpm, pauses, filler_words, volume, tone, tremor }
  -- 평가
  evaluation       jsonb,                   -- { star: {s,t,a,r}, competency: { score, evidence[], comment } }
  score            smallint check (score between 1 and 5),   -- evaluation의 점수를 꺼내 둔 값 (추이 조회용)
  weakness_tags    text[] not null default '{}',               -- weakness_tags.id 목록 (추이 조회용)
  feedback         jsonb,                   -- 연습 모드만: { strengths[], improvements[], guide, previous_attempt }
  vision           jsonb,                   -- 영상 분석 결과. 세부 항목, 저장 여부, 계산 위치 [미정] (PRD 10번)
  -- 재현을 위한 버전 기록
  llm_model        text,                    -- 이 답변을 평가한 LLM 모델
  stt_model        text,                    -- 전사에 쓴 STT 모델
  metrics_module   text,                    -- 음성 지표 계산 모듈 버전
  prompt_version   text,                    -- 평가 프롬프트 버전
  unique (question_id, attempt_no)
);
create index if not exists attempts_trend_idx on public.attempts (user_id, job, competency_id, attempted_at);
create index if not exists attempts_session_idx on public.attempts (session_id);
create index if not exists attempts_weakness_idx on public.attempts using gin (weakness_tags);

-- ---------------------------------------------------------------------------
-- 7. reports: 연습은 질문 단위 리포트, 실전은 종합 리포트. 처음 만들 때 저장하고 이후엔 DB에서 읽는다 [확정: 10.26].
--    같은 세션·질문의 리포트를 다시 만들면 insert가 아니라 upsert로 저장한다 (부분 유니크 인덱스).
-- ---------------------------------------------------------------------------
create table if not exists public.reports (
  id          uuid primary key default gen_random_uuid(),
  session_id  uuid not null references public.sessions (id) on delete cascade,
  type        text not null check (type in ('question', 'session')),
  question_id uuid references public.questions (id) on delete cascade,   -- type = 'question' 일 때만
  content     jsonb not null,
  llm_model      text,                  -- 리포트를 만든 LLM 모델 (attempts와 같은 이름)
  prompt_version text,                  -- 리포트 프롬프트 버전
  created_at  timestamptz not null default now(),
  check ((type = 'question' and question_id is not null) or (type = 'session' and question_id is null))
);
create unique index if not exists reports_session_uidx on public.reports (session_id) where type = 'session';
create unique index if not exists reports_question_uidx on public.reports (question_id) where type = 'question';

-- ---------------------------------------------------------------------------
-- 8. run_logs (F0-9): 노드 호출마다 시작에 행을 만들고 종료에 결과를 채운다.
--    기록 항목은 10.23 회의록 부록 "로깅 항목 검토"를 기준으로 정한다 (ARCHITECTURE의 run_logs 기록 항목).
-- ---------------------------------------------------------------------------
create table if not exists public.run_logs (
  id             uuid primary key default gen_random_uuid(),
  user_id        uuid references public.users (id),
  session_id     uuid references public.sessions (id) on delete set null,
  attempt_id     uuid references public.attempts (id) on delete set null,
  node           text not null,              -- 예: stt, metrics, llm_evaluation, llm_feedback, tts, question_generation
  model          text,                       -- 노드가 쓴 모델 (LLM, STT, TTS 모두. 역할은 node로 구분)
  prompt_version text,                       -- 노드가 쓴 프롬프트 버전
  status         text not null default 'running' check (status in ('running', 'success', 'failed', 'timeout')),
  started_at     timestamptz not null default now(),
  ended_at       timestamptz,
  duration_ms    integer,
  input_summary  jsonb,                      -- 원문이 아니라 요약 (실제 개인정보를 남기지 않는다)
  output_summary jsonb,
  tokens         jsonb,                      -- { prompt_tokens, completion_tokens, total_tokens, cached_tokens }
  error          text
);
create index if not exists run_logs_session_idx on public.run_logs (session_id, started_at);

-- ---------------------------------------------------------------------------
-- RLS: 모든 테이블에 켠다. 이미 켜 두었어도 다시 실행해도 괜찮다.
-- 정책이 하나도 없으면 anon, authenticated 는 아무것도 읽거나 쓸 수 없고, 백엔드의 service_role 키만 접근한다.
-- 프론트엔드가 직접 읽게 할 때(F7 이후)만 아래 정책 예시를 풀어서 쓴다.
-- ---------------------------------------------------------------------------
alter table public.users         enable row level security;
alter table public.competencies  enable row level security;
alter table public.weakness_tags enable row level security;
alter table public.sessions      enable row level security;
alter table public.questions     enable row level security;
alter table public.attempts      enable row level security;
alter table public.reports       enable row level security;
alter table public.run_logs      enable row level security;

-- (예시, F7 이후) 로그인한 사용자가 자기 시도만 읽기:
-- create policy "attempts_select_own" on public.attempts for select to authenticated
--   using (user_id in (select id from public.users where auth_user_id = auth.uid()));
-- (예시) 역량 목록은 누구나 읽기:
-- create policy "competencies_read_all" on public.competencies for select to anon, authenticated using (true);

-- ---------------------------------------------------------------------------
-- 개발용 초기화 (주의: 모든 데이터가 지워진다. 필요할 때만 이 블록만 선택해서 실행한다.)
-- ---------------------------------------------------------------------------
-- drop table if exists public.run_logs, public.reports, public.attempts, public.questions,
--   public.sessions, public.weakness_tags, public.competencies, public.users cascade;
