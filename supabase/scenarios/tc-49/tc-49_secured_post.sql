-- PA4 TC-49 (F04, AC-17, FR-21): Player A's post on Court 3, 19:00-21:00 on date D is Court
-- Secured (its hold was converted into a web booking), with 2 Approved requests (Player B and
-- Player C, 1 person each) and 1 Pending request (Player D). h = 2, a = 3, so q = 2 and r = 1;
-- the booking headcount is h + q = 4 (BR-18). Load it alone, from src/backend:
--
--   python -m app.cli.seed reset --sql ../../supabase/seed.sql \
--     --scenarios ../../supabase/scenarios/tc-49 --confirm-test-data
--
-- Then set the test clock to 10:30 on date D (before the 13:00 cancellation deadline).
with claim as (
    insert into public.court_claims (court_id, owner_id, period, kind, created_at)
    select co.id, u.id, tstzrange('{{D}} 19:00+07', '{{D}} 21:00+07', '[)'), 'booking',
           timestamptz '{{D}} 09:00+07'
    from auth.users u, public.courts co
    where u.email = 'playera@padminton.vn' and co.name = 'Court 3'
    returning id
),
booking as (
    insert into public.bookings (claim_id, source, headcount, total_price, confirmed_at)
    select id, 'web', 4, 300000, timestamptz '{{D}} 10:00+07' from claim
)
insert into public.recruitment_posts
    (claim_id, title, description, skill_min, skill_max, host_group_headcount,
     additional_places, approved_headcount, created_at)
select id, 'Post S - Court secured', 'Scenario data for TC-49.', 1, 5, 2, 3, 2,
       timestamptz '{{D}} 09:00+07'
from claim;

insert into public.join_requests
    (post_id, requester_id, group_size, skill_snapshot, group_skill_min, group_skill_max,
     status, created_at, decided_at)
select p.id, u.id, 1, 3, 3, 3, r.status, timestamptz '{{D}} 09:10+07', r.decided_at
from (values
        ('playerb@padminton.vn', 'approved', timestamptz '{{D}} 09:20+07'),
        ('playerc@padminton.vn', 'approved', timestamptz '{{D}} 09:20+07'),
        ('playerd@padminton.vn', 'pending', null::timestamptz)
     ) as r (requester, status, decided_at)
join public.recruitment_posts p on p.title = 'Post S - Court secured'
join auth.users u on u.email = r.requester;
