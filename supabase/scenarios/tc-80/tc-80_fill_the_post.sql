-- PA4 TC-80 (F08, AC-39, AC-42, AC-44; spec 4.2.18) and TC-81 (AC-41): P "Post P - Friday doubles"
-- (Player A, Court 2, 19:00-21:00 on D, N = 6, h = 4, a = 2, q = 0, r = 2, hold deadline 13:00)
-- with three Pending requests: R1 Player B (2 people), R2 Player C (1), R3 Player D (1).
-- Load it alone, from src/backend:
--
--   python -m app.cli.seed reset --sql ../../supabase/seed.sql \
--     --scenarios ../../supabase/scenarios/tc-80 --confirm-test-data
--
-- Then set the test clock to 11:00:00 on date D.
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
select id, 'Post P - Friday doubles', 'Scenario data for TC-80 and TC-81.', 3, 5, 4, 2, 0,
       timestamptz '{{D}} 10:00+07'
from claim;

insert into public.join_requests
    (post_id, requester_id, group_size, skill_snapshot, group_skill_min, group_skill_max,
     status, created_at, decided_at)
select p.id, u.id, r.size, r.skill, r.skill, r.skill, r.status, timestamptz '{{D}} 10:10+07',
       r.decided_at
from (values
        ('playerb@padminton.vn', 2, 3, 'pending', null::timestamptz),
        ('playerc@padminton.vn', 1, 3, 'pending', null::timestamptz),
        ('playerd@padminton.vn', 1, 3, 'pending', null::timestamptz)
     ) as r (requester, size, skill, status, decided_at)
join public.recruitment_posts p on p.title = 'Post P - Friday doubles'
join auth.users u on u.email = r.requester;
