"""SQL for the facility configuration and the courts (venues, price_rules, courts; PA3 5.2.1)."""

from sqlalchemy import Connection, Row, text

from app.domain.enums import CourtStatus
from app.domain.venue import Court, PriceRule, VenueConfig

_SELECT_VENUE = text(
    "select name, address, opening_time, closing_time, base_price from public.venues where id = 1"
)
_SELECT_PRICE_RULES = text(
    "select lower(minutes) as start_minute, upper(minutes) as end_minute, price"
    " from public.price_rules order by lower(minutes)"
)
_SELECT_COURTS = text("select id, name, description, status from public.courts order by id")
_SELECT_COURT = text("select id, name, description, status from public.courts where id = :id")


class SqlVenueRepository:
    def __init__(self, connection: Connection) -> None:
        self._connection = connection

    def get_venue(self) -> VenueConfig | None:
        row = self._connection.execute(_SELECT_VENUE).one_or_none()
        if row is None:
            return None
        rules = tuple(
            PriceRule(start_minute=r.start_minute, end_minute=r.end_minute, price=r.price)
            for r in self._connection.execute(_SELECT_PRICE_RULES)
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
        return [_court(row) for row in self._connection.execute(_SELECT_COURTS)]

    def get_court(self, court_id: int) -> Court | None:
        row = self._connection.execute(_SELECT_COURT, {"id": court_id}).one_or_none()
        return _court(row) if row is not None else None


def _court(row: Row) -> Court:
    return Court(
        id=row.id, name=row.name, description=row.description, status=CourtStatus(row.status)
    )
