-- 개발용 가상 사용자 3명(페르소나1~3) (F0-8). 실제 개인정보가 아니다.
-- F7 전에는 로그인된 것으로 가정해서, 백엔드가 이 고정 ID를 가리키면 된다.
-- 여러 번 실행해도 중복으로 들어가지 않는다 (같은 ID가 있으면 건너뜀).
-- 001_schema.sql을 먼저 적용해야 한다. 실행: apply_schema.py --seed
insert into public.users (id, display_name)
values ('00000000-0000-0000-0000-000000000001', '페르소나1')
on conflict (id) do nothing;

insert into public.users (id, display_name)
values ('00000000-0000-0000-0000-000000000002', '페르소나2')
on conflict (id) do nothing;

insert into public.users (id, display_name)
values ('00000000-0000-0000-0000-000000000003', '페르소나3')
on conflict (id) do nothing;


