-- PA4 TC-79 (F08, AC-37): Player A's post P, "Post P - Friday doubles", Recruiting on Court 2,
-- 19:00-21:00 on D: [Average, Good], h = 4, a = 2, q = 0 (r = 2); created at 10:00:00 on D, so
-- the hold deadline is 13:00:00 (BR-07). No join request. Load it alone, from src/backend:
--
--   python -m app.cli.seed reset --sql ../../supabase/seed.sql \
--     --scenarios ../../supabase/scenarios/f08-post --confirm-test-data
--
-- Then set the test clock to 10:00:00 on date D.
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
select id, 'Post P - Friday doubles', 'Scenario data for TC-79.', 3, 5, 4, 2, 0,
       timestamptz '{{D}} 10:00+07'
from claim;
