-- PA4 TC-90 (F10, AC-49; added in PA5): Player A's post P "Post P - Friday doubles"
-- (Court 2, 19:00-21:00 on D, [Average, Good], h = 4, a = 2, created at 10:00:00, so the hold
-- deadline is 13:00:00) has a Pending request of Player B (1 person). No notification exists:
-- the run approves the request, which records Player B's notification. Load it alone, from
-- src/backend:
--
--   python -m app.cli.seed reset --sql ../../supabase/seed.sql \
--     --scenarios ../../supabase/scenarios/tc-90 --confirm-test-data
--
-- Then set the test clock to 11:00:00 on date D; the run moves it to 11:05:00 and 11:10:00.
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
select id, 'Post P - Friday doubles', 'Scenario data for TC-90.', 3, 5, 4, 2, 0,
       timestamptz '{{D}} 10:00+07'
from claim;

insert into public.join_requests
    (post_id, requester_id, group_size, skill_snapshot, group_skill_min, group_skill_max,
     status, created_at)
select p.id, u.id, 1, 3, 3, 3, 'pending', timestamptz '{{D}} 10:10+07'
from public.recruitment_posts p, auth.users u
where p.title = 'Post P - Friday doubles' and u.email = 'playerb@padminton.vn';
