-- PA4 TC-54 (F06, AC-29) and TC-57 (AC-33): Player A's post P, "Post P - Friday doubles", on
-- Court 2, 19:00-21:00 on D: [Average, Good], h = 4, a = 2, created at 10:00:00, so the hold
-- deadline is 13:00:00 (BR-07). R1 of Player B (group of 1, Average) is Approved (q = 1, r = 1);
-- R2 of Player C (group of 1, Average) is Pending. Player D has no request.
-- Load it alone, from src/backend:
--
--   python -m app.cli.seed reset --sql ../../supabase/seed.sql \
--     --scenarios ../../supabase/scenarios/tc-54 --confirm-test-data
--
-- Then set the test clock to 12:59:59 on D (TC-54) or 10:30:00 on D (TC-57).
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
select id, 'Post P - Friday doubles', 'Scenario data for TC-54 and TC-57.', 3, 5, 4, 2, 1,
       timestamptz '{{D}} 10:00+07'
from claim;

insert into public.join_requests
    (post_id, requester_id, group_size, skill_snapshot, group_skill_min, group_skill_max,
     status, created_at, decided_at)
select p.id, u.id, 1, 3, 3, 3, r.status, timestamptz '{{D}} 10:10+07', r.decided_at
from (values
        ('playerb@padminton.vn', 'approved', timestamptz '{{D}} 10:15+07'),
        ('playerc@padminton.vn', 'pending', null::timestamptz)
     ) as r (requester, status, decided_at)
join public.recruitment_posts p on p.title = 'Post P - Friday doubles'
join auth.users u on u.email = r.requester;
