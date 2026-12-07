"""SQL for the facility configuration and the courts (venues, price_rules, courts; PA3 5.2.1)."""

from sqlalchemy import Connection, Row, text

from app.domain.enums import CourtStatus
from app.domain.venue import Court, PriceRule, VenueConfig

_SELECT_VENUE = text("""
select v.name, v.address, v.opening_time, v.closing_time, v.base_price,
       lower(p.minutes) as start_minute, upper(p.minutes) as end_minute, p.price
from public.venues v left join public.price_rules p on true
where v.id = 1
order by lower(p.minutes)
""")
_SELECT_COURTS = text("select id, name, description, status from public.courts order by id")
_SELECT_COURT = text("select id, name, description, status from public.courts where id = :id")


class SqlVenueRepository:
    def __init__(self, connection: Connection) -> None:
        self._connection = connection

    def get_venue(self) -> VenueConfig | None:
        rows = self._connection.execute(_SELECT_VENUE).all()
        if not rows:
            return None
        row = rows[0]
        rules = tuple(
            PriceRule(start_minute=r.start_minute, end_minute=r.end_minute, price=r.price)
            for r in rows
            if r.price is not None
        )
        return VenueConfig(
            name=row.name,
            address=row.address,
            opening_time=row.opening_time,
            closing_time=row.closing_time,
            base_price=row.base_price,
            price_rules=rules,
        )


class SqlCourtRepository:
    def __init__(self, connection: Connection) -> None:
        self._connection = connection

    def list_courts(self) -> list[Court]:
        return [court_from_row(row) for row in self._connection.execute(_SELECT_COURTS)]

    def get_court(self, court_id: int) -> Court | None:
        row = self._connection.execute(_SELECT_COURT, {"id": court_id}).one_or_none()
        return court_from_row(row) if row is not None else None


def court_from_row(row: Row) -> Court:
    return Court(
        id=row.id, name=row.name, description=row.description, status=CourtStatus(row.status)
    )
