-- Recruitment board data (UC-09): PA4 TC-33, TC-34, TC-35 and TC-78, and the F07 demo.
--
-- This folder is NOT loaded by a default reset: the four holds below would put Player A and
-- Player B at the limit of two valid holds and occupy the evening of date D, which changes the
-- result of other test cases. Load it only for the board cases, from src/backend:
--
--   python -m app.cli.seed reset --sql ../../supabase/seed.sql \
--     --scenarios ../../supabase/scenarios/uc-09 --confirm-test-data
--
-- Then set the test clock to 10:00 on date D. The board shows exactly posts A to D. The other
-- three posts must stay hidden: one is Full, one has an expired hold, one has already started.

-- TC-33 pre-conditions: four Recruiting posts with a held court on date D. A hold ends 6 hours
-- before the start. Post A already has one approved player, so remaining places differ.
with wanted (code, host, court, start_at, skill_min, skill_max, places, approved, title) as (
    values
        ('A', 'playera@padminton.vn', 'Court 1', timestamptz '{{D}} 18:00+07', 3, 5, 3, 1,
         'Post A - Doubles after work'),
        ('B', 'playerb@padminton.vn', 'Court 2', timestamptz '{{D}} 20:00+07', 1, 3, 2, 0,
         'Post B - Beginners welcome'),
        ('C', 'playera@padminton.vn', 'Court 3', timestamptz '{{D}} 19:00+07', 4, 5, 4, 0,
         'Post C - Competitive games'),
        ('D', 'playerb@padminton.vn', 'Court 4', timestamptz '{{D}} 17:00+07', 3, 4, 1, 0,
         'Post D - One more for doubles')
),
claims as (
    insert into public.court_claims (court_id, owner_id, period, kind, expires_at, created_at)
    select co.id, u.id, tstzrange(w.start_at, w.start_at + interval '1 hour', '[)'),
           'temporary_hold', w.start_at - interval '6 hours', timestamptz '{{D}} 09:00+07'
    from wanted w
    join auth.users u on u.email = w.host
    join public.courts co on co.name = w.court
    returning id, court_id, period
)
insert into public.recruitment_posts
    (claim_id, title, description, skill_min, skill_max, host_group_headcount,
     additional_places, approved_headcount, created_at)
select c.id, w.title, 'Scenario data for TC-33, post ' || w.code || '.', w.skill_min, w.skill_max,
       2, w.places, w.approved, timestamptz '{{D}} 09:00+07'
from claims c
join public.courts co on co.id = c.court_id
join wanted w on w.court = co.name and w.start_at = lower(c.period);

-- Hidden: Full (Court Secured, both places taken) on D + 1.
with claim as (
    insert into public.court_claims (court_id, owner_id, period, kind)
    select co.id, u.id, tstzrange('{{D+1}} 18:00+07', '{{D+1}} 19:00+07', '[)'), 'booking'
    from auth.users u, public.courts co
    where u.email = 'playerc@padminton.vn' and co.name = 'Court 1'
    returning id
),
booking as (
    insert into public.bookings (claim_id, source, headcount, total_price)
    select id, 'web', 4, 150000 from claim
)
insert into public.recruitment_posts
    (claim_id, title, skill_min, skill_max, host_group_headcount, additional_places,
     approved_headcount)
select id, 'Hidden - Already full', 2, 4, 2, 2, 2 from claim;

-- Hidden: the hold expired yesterday. No job updates the stored row (DG-02).
with claim as (
    insert into public.court_claims (court_id, owner_id, period, kind, expires_at, created_at)
    select co.id, u.id, tstzrange('{{D+1}} 19:00+07', '{{D+1}} 20:00+07', '[)'),
           'temporary_hold', now() - interval '1 day', now() - interval '2 days'
    from auth.users u, public.courts co
    where u.email = 'playerd@padminton.vn' and co.name = 'Court 2'
    returning id
)
insert into public.recruitment_posts
    (claim_id, title, skill_min, skill_max, host_group_headcount, additional_places)
select id, 'Hidden - Hold expired', 1, 5, 1, 3 from claim;

-- Hidden: the session started yesterday.
with claim as (
    insert into public.court_claims (court_id, owner_id, period, kind)
    select co.id, u.id,
           tstzrange(y.start_at, y.start_at + interval '1 hour', '[)'), 'booking'
    from auth.users u, public.courts co,
         (select (((now() at time zone 'Asia/Ho_Chi_Minh')::date - 1) + time '18:00')
                     at time zone 'Asia/Ho_Chi_Minh' as start_at) y
    where u.email = 'playere@padminton.vn' and co.name = 'Court 3'
    returning id
),
booking as (
    insert into public.bookings (claim_id, source, headcount, total_price)
    select id, 'web', 2, 150000 from claim
)
insert into public.recruitment_posts
    (claim_id, title, skill_min, skill_max, host_group_headcount, additional_places)
select id, 'Hidden - Already started', 1, 5, 2, 2 from claim;

-- The approved requests behind approved_headcount (A: 1 place, the Full post: 2 places).
insert into public.join_requests
    (post_id, requester_id, group_size, skill_snapshot, group_skill_min, group_skill_max,
     status, decided_at)
select p.id, u.id, r.size, r.skill, r.skill, r.skill, 'approved', now()
from (values
        ('Post A - Doubles after work', 'playere@padminton.vn', 1, 4),
        ('Hidden - Already full', 'playerd@padminton.vn', 2, 3)
     ) as r (title, requester, size, skill)
join public.recruitment_posts p on p.title = r.title
join auth.users u on u.email = r.requester;
