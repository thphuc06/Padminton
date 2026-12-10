-- PA4 TC-58 (F08, AC-06, AC-38b): two [Average, Good] posts of Player A with r = 2 on D:
--   P "Post P - Friday doubles" on Court 2, 19:00-21:00, with a Pending request of Player B (Average, group of 1);
--   P2 "Post P2 - Saturday doubles" on Court 3, 19:00-21:00, with no request.
-- Both created at 10:00:00 on D (hold deadline 13:00:00). Load it alone, from src/backend:
--
--   python -m app.cli.seed reset --sql ../../supabase/seed.sql \
--     --scenarios ../../supabase/scenarios/tc-58 --confirm-test-data
--
-- Then set the test clock to 10:30:00 on date D.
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
select id, 'Post P - Friday doubles', 'Scenario data for TC-58.', 3, 5, 4, 2, 0,
       timestamptz '{{D}} 10:00+07'
from claim;

with claim as (
    insert into public.court_claims (court_id, owner_id, period, kind, expires_at, created_at)
    select co.id, u.id, tstzrange('{{D}} 19:00+07', '{{D}} 21:00+07', '[)'), 'temporary_hold',
           timestamptz '{{D}} 13:00+07', timestamptz '{{D}} 10:00+07'
    from auth.users u, public.courts co
    where u.email = 'playera@padminton.vn' and co.name = 'Court 3'
    returning id
)
insert into public.recruitment_posts
    (claim_id, title, description, skill_min, skill_max, host_group_headcount,
     additional_places, approved_headcount, created_at)
select id, 'Post P2 - Saturday doubles', 'Scenario data for TC-58.', 3, 5, 4, 2, 0,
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
