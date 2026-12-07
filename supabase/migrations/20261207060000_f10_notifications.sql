-- FR-50: write the notification in the transaction that changes the request or books the court.
-- Claim holds and external customers have no player booking notification. The booking insert
-- covers both direct and post-linked bookings, while FR-51 warnings are computed on read.

create unique index uq_notifications_request
    on public.notifications (join_request_id)
    where join_request_id is not null;

create unique index uq_notifications_booking
    on public.notifications (booking_claim_id)
    where booking_claim_id is not null;

-- A notification follows its source when test-data cleanup or a purge deletes that source.
alter table public.notifications
    drop constraint notifications_join_request_id_fkey,
    add constraint notifications_join_request_id_fkey
        foreign key (join_request_id) references public.join_requests (id) on delete cascade,
    drop constraint notifications_booking_claim_id_fkey,
    add constraint notifications_booking_claim_id_fkey
        foreign key (booking_claim_id) references public.bookings (claim_id) on delete cascade;

create function public.record_request_notification()
returns trigger
language plpgsql
set search_path = ''
as $$
begin
    insert into public.notifications (recipient_id, type, join_request_id, created_at)
    values (new.requester_id, 'request_' || new.status, new.id, new.decided_at)
    on conflict (join_request_id) where join_request_id is not null do nothing;
    return new;
end;
$$;

revoke execute on function public.record_request_notification() from public, anon, authenticated;

create trigger on_join_request_decided
after update of status on public.join_requests
for each row
when (old.status = 'pending' and new.status in ('approved', 'rejected'))
execute function public.record_request_notification();

create function public.record_booking_notification()
returns trigger
language plpgsql
set search_path = ''
as $$
begin
    insert into public.notifications (recipient_id, type, booking_claim_id, created_at)
    select p.id, 'booking_confirmed', new.claim_id, new.confirmed_at
    from public.court_claims c
    join public.user_profiles p on p.id = c.owner_id
    where c.id = new.claim_id and p.role = 'player'
    on conflict (booking_claim_id) where booking_claim_id is not null do nothing;
    return new;
end;
$$;

revoke execute on function public.record_booking_notification() from public, anon, authenticated;

create trigger on_web_booking_confirmed
after insert on public.bookings
for each row
when (new.source = 'web')
execute function public.record_booking_notification();
