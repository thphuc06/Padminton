-- PA4 TC-55 (F06, AC-30): Player A already has 2 valid holds (L = 2): post P on Court 2,
-- 19:00-21:00 on D, created at 10:00:00 (deadline 13:00:00), and post Q on Court 3, 19:00-21:00
-- on D + 1, created at 10:00:00 on D (deadline min(10:00 on D + 2, 13:00 on D + 1) = 13:00 on
-- D + 1). Court 4 is free.
-- Load it alone, from src/backend:
--
--   python -m app.cli.seed reset --sql ../../supabase/seed.sql \
--     --scenarios ../../supabase/scenarios/tc-55 --confirm-test-data
--
-- Then set the test clock to 10:30:00 on D.
with claim as (
    insert into public.court_claims (court_id, owner_id, period, kind, expires_at, created_at)
    select co.id, u.id, tstzrange('{{D}} 19:00+07', '{{D}} 21:00+07', '[)'), 'temporary_hold',
           timestamptz '{{D}} 13:00+07', timestamptz '{{D}} 10:00+07'
    from auth.users u, public.courts co
    where u.email = 'playera@padminton.vn' and co.name = 'Court 2'
    returning id
)
insert into public.recruitment_posts
    (claim_id, title, description, skill_min, skill_max, host_group_headcount,
     additional_places, approved_headcount, created_at)
select id, 'Post P - Friday doubles', 'Scenario data for TC-55.', 3, 5, 4, 2, 0,
       timestamptz '{{D}} 10:00+07'
from claim;
with claim as (
    insert into public.court_claims (court_id, owner_id, period, kind, expires_at, created_at)
    select co.id, u.id, tstzrange('{{D+1}} 19:00+07', '{{D+1}} 21:00+07', '[)'), 'temporary_hold',
           timestamptz '{{D+1}} 13:00+07', timestamptz '{{D}} 10:00+07'
    from auth.users u, public.courts co
    where u.email = 'playera@padminton.vn' and co.name = 'Court 3'
    returning id
)
insert into public.recruitment_posts
    (claim_id, title, description, skill_min, skill_max, host_group_headcount,
     additional_places, approved_headcount, created_at)
select id, 'Post Q - Saturday doubles', 'Scenario data for TC-55.', 3, 5, 4, 2, 0,
       timestamptz '{{D}} 10:00+07'
from claim;
