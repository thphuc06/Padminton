-- PA4 TC-88 (F06, AC-31, AC-34): Player A's post P, "Post P - Friday doubles", on Court 2,
-- 19:00-21:00 on D: [Average, Good], h = 4, a = 2, hold deadline 13:00:00. Players B and C
-- (groups of 1) are Approved, so q = a = 2 and the post is Full; Player D's request became
-- Invalid when the post filled (FR-46).
-- Load it alone, from src/backend:
--
--   python -m app.cli.seed reset --sql ../../supabase/seed.sql \
--     --scenarios ../../supabase/scenarios/tc-88 --confirm-test-data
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
select id, 'Post P - Friday doubles', 'Scenario data for TC-88.', 3, 5, 4, 2, 2,
       timestamptz '{{D}} 10:00+07'
from claim;

insert into public.join_requests
    (post_id, requester_id, group_size, skill_snapshot, group_skill_min, group_skill_max,
     status, created_at, decided_at)
select p.id, u.id, 1, 3, 3, 3, r.status, timestamptz '{{D}} 10:10+07', r.decided_at
from (values
        ('playerb@padminton.vn', 'approved', timestamptz '{{D}} 10:15+07'),
        ('playerc@padminton.vn', 'approved', timestamptz '{{D}} 10:20+07'),
        ('playerd@padminton.vn', 'invalid', timestamptz '{{D}} 10:20+07')
     ) as r (requester, status, decided_at)
join public.recruitment_posts p on p.title = 'Post P - Friday doubles'
join auth.users u on u.email = r.requester;
