-- PA4 TC-51 (F05, AC-23): three independent occupied intervals at 18:00-19:00 on date D.
--   Court 1: Confirmed web booking of Player A (VND 150,000).
--   Court 2: valid recruitment hold of Player A's post, created at 10:00:00 on D, so its
--            deadline is min(10:00 on D + 2, 18:00 on D - 6 h) = 12:00:00 on D (BR-07).
--   Court 3: a valid soft lock of Player B, created during the run through the API (another
--            party's soft lock), because a soft lock must be issued by the server clock.
-- Court 4, 18:00-19:00 stays free for the player's call to the booking-entry API.
-- Load it alone, from src/backend:
--
--   python -m app.cli.seed reset --sql ../../supabase/seed.sql \
--     --scenarios ../../supabase/scenarios/tc-51 --confirm-test-data
--
-- Then set the test clock to 10:30:00 on date D.
with claim as (
    insert into public.court_claims (court_id, owner_id, period, kind, created_at)
    select co.id, u.id, tstzrange('{{D}} 18:00+07', '{{D}} 19:00+07', '[)'), 'booking',
           timestamptz '{{D}} 09:00+07'
    from auth.users u, public.courts co
    where u.email = 'playera@padminton.vn' and co.name = 'Court 1'
    returning id
)
insert into public.bookings (claim_id, source, headcount, total_price, confirmed_at)
select id, 'web', 4, 150000, timestamptz '{{D}} 09:00+07' from claim;

with claim as (
    insert into public.court_claims (court_id, owner_id, period, kind, expires_at, created_at)
    select co.id, u.id, tstzrange('{{D}} 18:00+07', '{{D}} 19:00+07', '[)'), 'temporary_hold',
           timestamptz '{{D}} 12:00+07', timestamptz '{{D}} 10:00+07'
    from auth.users u, public.courts co
    where u.email = 'playera@padminton.vn' and co.name = 'Court 2'
    returning id
)
insert into public.recruitment_posts
    (claim_id, title, description, skill_min, skill_max, host_group_headcount,
     additional_places, created_at)
select id, 'Post H - Early evening', 'Scenario data for TC-51.', 3, 5, 2, 2,
       timestamptz '{{D}} 10:00+07'
from claim;
