-- PA4 TC-40 and TC-41 (F03, AC-11e, AC-12a-c): Player A's recruitment post P holds Court 2,
-- 19:00-21:00 on date D. Created at 10:00 on D, so the hold deadline is 13:00 on D (BR-07).
-- Load it alone, from src/backend:
--
--   python -m app.cli.seed reset --sql ../../supabase/seed.sql \
--     --scenarios ../../supabase/scenarios/tc-40-41 --confirm-test-data
--
-- Then set the test clock to 10:30 on date D.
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
     additional_places, created_at)
select id, 'Post P - Friday doubles', 'Scenario data for TC-40 and TC-41.', 3, 5, 4, 2,
       timestamptz '{{D}} 10:00+07'
from claim;
