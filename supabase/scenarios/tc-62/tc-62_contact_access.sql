-- PA4 TC-62 (F08, AC-42): P "Post P - Friday doubles" (Player A, Court 2, 19:00-21:00 on D, r = 2, hold
-- deadline 13:00:00) has a Pending request of Player B (1 person). Player C has no request.
-- Load it alone, from src/backend:
--
--   python -m app.cli.seed reset --sql ../../supabase/seed.sql \
--     --scenarios ../../supabase/scenarios/tc-62 --confirm-test-data
--
-- Then set the test clock to 11:00:00 on date D; the run moves it to 13:00:00, 18:59:59,
-- 19:00:00 and 19:00:01.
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
select id, 'Post P - Friday doubles', 'Scenario data for TC-62.', 3, 5, 4, 2, 0,
       timestamptz '{{D}} 10:00+07'
from claim;

insert into public.join_requests
    (post_id, requester_id, group_size, skill_snapshot, group_skill_min, group_skill_max,
     status, created_at, decided_at)
select p.id, u.id, r.size, r.skill, r.skill, r.skill, r.status, timestamptz '{{D}} 10:10+07',
       r.decided_at
from (values
        ('playerb@padminton.vn', 1, 3, 'pending', null::timestamptz)
     ) as r (requester, size, skill, status, decided_at)
join public.recruitment_posts p on p.title = 'Post P - Friday doubles'
join auth.users u on u.email = r.requester;
