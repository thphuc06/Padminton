-- PA4 TC-91 (F10, AC-50; added in PA5): Player A has two posts on D, both created at
-- 10:00:00, so both holds expire at min(10:00 on D + 2, 19:00 - 6 h) = 13:00:00 (BR-07):
--   P "Post P - Friday doubles" on Court 2, 19:00-21:00;
--   Q "Post Q - Second court" on Court 3, 19:00-21:00 (the run converts it into a booking).
-- Both accept [Average, Good] with h = 4, a = 2, q = 0. Load it alone, from src/backend:
--
--   python -m app.cli.seed reset --sql ../../supabase/seed.sql \
--     --scenarios ../../supabase/scenarios/tc-91 --confirm-test-data
--
-- Then set the test clock to 12:15:00 on date D; the run moves it to 12:29:59, 12:30:00,
-- 12:30:01, 12:59:59 and 13:00:00.
with wanted (title, court) as (
    values ('Post P - Friday doubles', 'Court 2'), ('Post Q - Second court', 'Court 3')
),
claims as (
    insert into public.court_claims (court_id, owner_id, period, kind, expires_at, created_at)
    select co.id, u.id, tstzrange('{{D}} 19:00+07', '{{D}} 21:00+07', '[)'), 'temporary_hold',
           timestamptz '{{D}} 13:00+07', timestamptz '{{D}} 10:00+07'
    from wanted w
    join public.courts co on co.name = w.court
    join auth.users u on u.email = 'playera@padminton.vn'
    returning id, court_id
)
insert into public.recruitment_posts
    (claim_id, title, description, skill_min, skill_max, host_group_headcount,
     additional_places, approved_headcount, created_at)
select c.id, w.title, 'Scenario data for TC-91.', 3, 5, 4, 2, 0, timestamptz '{{D}} 10:00+07'
from claims c
join public.courts co on co.id = c.court_id
join wanted w on w.court = co.name;
