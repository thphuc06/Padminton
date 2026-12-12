-- PA4 TC-50 (F05, AC-11c, AC-19, AC-20; spec 4.2.10): Court 1 on date D + 1 has
--   B1: web booking by Player B, 18:00-19:00, VND 150,000 (peak);
--   B2: web booking by Player B, 21:00-22:00, VND 120,000;
--   post P of Player A with a valid hold on 20:00-21:00, created at 09:00:00 on D, so the hold
--   deadline is min(09:00 on D + 2, 20:00 on D + 1 - 6 h) = 14:00:00 on D + 1 (BR-07).
-- 19:00-20:00 on D + 1 has no occupancy right. Load it alone, from src/backend:
--
--   python -m app.cli.seed reset --sql ../../supabase/seed.sql \
--     --scenarios ../../supabase/scenarios/tc-50 --confirm-test-data
--
-- Then set the test clock to 10:00:00 on date D.
with claim as (
    insert into public.court_claims (court_id, owner_id, period, kind, created_at)
    select co.id, u.id, tstzrange(b.starts, b.ends, '[)'), 'booking', timestamptz '{{D}} 09:00+07'
    from (values
            (timestamptz '{{D+1}} 18:00+07', timestamptz '{{D+1}} 19:00+07'),
            (timestamptz '{{D+1}} 21:00+07', timestamptz '{{D+1}} 22:00+07')
         ) as b (starts, ends),
         auth.users u, public.courts co
    where u.email = 'playerb@padminton.vn' and co.name = 'Court 1'
    returning id, lower(period) as starts
)
insert into public.bookings (claim_id, source, headcount, total_price, confirmed_at)
select id, 'web', 4,
       case when starts = timestamptz '{{D+1}} 18:00+07' then 150000 else 120000 end,
       timestamptz '{{D}} 09:00+07'
from claim;

with claim as (
    insert into public.court_claims (court_id, owner_id, period, kind, expires_at, created_at)
    select co.id, u.id, tstzrange('{{D+1}} 20:00+07', '{{D+1}} 21:00+07', '[)'), 'temporary_hold',
           timestamptz '{{D+1}} 14:00+07', timestamptz '{{D}} 09:00+07'
    from auth.users u, public.courts co
    where u.email = 'playera@padminton.vn' and co.name = 'Court 1'
    returning id
)
insert into public.recruitment_posts
    (claim_id, title, description, skill_min, skill_max, host_group_headcount,
     additional_places, created_at)
select id, 'Post P - Late doubles', 'Scenario data for TC-50.', 3, 5, 4, 2,
       timestamptz '{{D}} 09:00+07'
from claim;
