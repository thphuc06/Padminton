"""Administration queries for the shared venue configuration and claims."""

from datetime import datetime, time

from sqlalchemy import Connection, text

from app.domain.booking import BookingSource
from app.domain.enums import ClaimKind, ClaimStatus, CourtStatus
from app.domain.facility import FacilityEntry
from app.domain.schedule import CourtOccupancy
from app.domain.venue import Court, PriceRule
from app.repositories.venue import SqlCourtRepository, SqlVenueRepository, court_from_row

_ENTRIES = text("""
select c.id, c.court_id, c.kind, c.status, c.expires_at,
       lower(c.period) as start_at, upper(c.period) as end_at,
       owner.display_name, b.source, b.customer_name, b.headcount, b.total_price
from public.court_claims c
join public.user_profiles owner on owner.id = c.owner_id
left join public.bookings b on b.claim_id = c.id
where c.period && tstzrange(:start_at, :end_at, '[)')
  and (cast(:court_id as bigint) is null or c.court_id = :court_id)
  and (b.claim_id is not null or (c.status = 'active' and c.expires_at > :now))
order by c.court_id, lower(c.period), c.id
""")

_HOURS_CONFLICTS = text("""
select courts.name, lower(c.period) as start_at, upper(c.period) as end_at
from public.court_claims c
join public.courts on courts.id = c.court_id
where c.status = 'active' and upper(c.period) > :now
  and (c.kind = 'booking' or (c.kind = 'temporary_hold' and c.expires_at > :now))
  and ((lower(c.period) at time zone :tz)::time < :opens
       or (upper(c.period) at time zone :tz)::time > :closes
       or (lower(c.period) at time zone :tz)::date <> (upper(c.period) at time zone :tz)::date)
order by c.court_id, lower(c.period)
""")


class SqlFacilityRepository:
    def __init__(self, connection: Connection) -> None:
        self._connection = connection
        self.venues = SqlVenueRepository(connection)
        self.courts = SqlCourtRepository(connection)

    def court_name_exists(self, name: str, current_id: int | None) -> bool:
        return (
            self._connection.execute(
                text(
                    "select id from public.courts where lower(name) = lower(:name)"
                    " and id <> :current_id limit 1"
                ),
                {"name": name, "current_id": current_id or 0},
            ).first()
            is not None
        )

    def save_court(
        self,
        court_id: int | None,
        name: str,
        description: str | None,
        status: CourtStatus,
        now: datetime,
    ) -> Court | None:
        if court_id is None:
            statement = """
                insert into public.courts (name, description, status, created_at)
                values (:name, :description, :status, :now)
            """
        else:
            statement = """
                update public.courts set name = :name, description = :description, status = :status
                where id = :id
            """
        row = self._connection.execute(
            text(statement + " returning id, name, description, status"),
            {
                "id": court_id,
                "name": name,
                "description": description,
                "status": status.value,
                "now": now,
            },
        ).one_or_none()
        return court_from_row(row) if row is not None else None

    def upcoming_counts(self, now: datetime) -> dict[int, int]:
        rows = self._connection.execute(
            text(
                "select court_id, count(*) as upcoming from public.court_claims"
                " where kind = 'booking' and status = 'active' and lower(period) > :now"
                " group by court_id"
            ),
            {"now": now},
        )
        return {row.court_id: row.upcoming for row in rows}

    def hours_conflicts(
        self,
        opens: time,
        closes: time,
        now: datetime,
        time_zone: str,
    ) -> list[tuple[str, datetime, datetime]]:
        rows = self._connection.execute(
            _HOURS_CONFLICTS, {"opens": opens, "closes": closes, "now": now, "tz": time_zone}
        )
        return [(name, start, end) for name, start, end in rows]

    def save_hours(self, opens: time, closes: time, now: datetime) -> None:
        self._connection.execute(
            text(
                "update public.venues set opening_time = :opens, closing_time = :closes,"
                " updated_at = :now where id = 1"
            ),
            {"opens": opens, "closes": closes, "now": now},
        )

    def save_prices(self, base: int, rules: tuple[PriceRule, ...], now: datetime) -> None:
        self._connection.execute(
            text("update public.venues set base_price = :base, updated_at = :now where id = 1"),
            {"base": base, "now": now},
        )
        self._connection.execute(text("delete from public.price_rules"))
        if rules:
            self._connection.execute(
                text(
                    "insert into public.price_rules (minutes, price)"
                    " values (int4range(:start_minute, :end_minute, '[)'), :price)"
                ),
                [
                    {
                        "start_minute": rule.start_minute,
                        "end_minute": rule.end_minute,
                        "price": rule.price,
                    }
                    for rule in rules
                ],
            )

    def schedule_entries(
        self,
        start: datetime,
        end: datetime,
        court_id: int | None,
        now: datetime,
    ) -> list[FacilityEntry]:
        rows = self._connection.execute(
            _ENTRIES, {"start_at": start, "end_at": end, "court_id": court_id, "now": now}
        )
        return [
            FacilityEntry(
                row.id,
                CourtOccupancy(
                    row.court_id,
                    ClaimKind(row.kind),
                    ClaimStatus(row.status),
                    row.start_at,
                    row.end_at,
                    row.expires_at,
                ),
                row.display_name,
                BookingSource(row.source) if row.source else None,
                row.customer_name,
                row.headcount,
                row.total_price,
            )
            for row in rows
        ]
