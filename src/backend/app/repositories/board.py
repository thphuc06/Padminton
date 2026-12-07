"""SQL of the recruitment board (F07: FR-36-FR-38; PA3 Section 5.3.2, query Q3).

Date bounds and the "not started yet" condition compare lower(period) directly, so they can use
idx_claims_start; each claim then finds its post through recruitment_posts_claim_id_key. The
time-of-day, skill and capacity filters apply to those rows (PA3 5.3.2 deliberately has no
index on the skill columns). Every value is a bound parameter; the ORDER BY clauses are fixed
strings chosen by enum, never built from input.
"""

from sqlalchemy import text

from app.domain.recruitment import PostRecord
from app.domain.recruitment_board import BoardQuery, BoardSort, SortOrder
from app.repositories.posts import _SELECT_POSTS, SqlPostRepository

# BR-19, "accepting requests": a valid hold or a booked court, places left, not started yet.
_ACCEPTING = (
    "lower(c.period) > :now",
    "c.status = 'active'",
    "(c.kind = 'booking' or c.expires_at > :now)",
    "p.approved_headcount < p.additional_places",
)

_LOCAL_START = "cast(lower(c.period) at time zone 'Asia/Ho_Chi_Minh' as time)"

# BoardQuery attribute -> condition, used only when the attribute is set (FR-37: AND).
_FILTERS = {
    "skill": ":skill between p.skill_min and p.skill_max",
    "day_start": "lower(c.period) >= :day_start",
    "day_end": "lower(c.period) < :day_end",
    "start_from": f"{_LOCAL_START} >= :start_from",
    "start_to": f"{_LOCAL_START} <= :start_to",
}

# FR-38, BR-13: skill uses the lowest accepted level, ties by ascending start time in both
# directions. The id makes the order of simultaneous sessions stable.
_ORDER_BY = {
    (BoardSort.START, SortOrder.ASC): "lower(c.period) asc, p.id",
    (BoardSort.START, SortOrder.DESC): "lower(c.period) desc, p.id",
    (BoardSort.SKILL, SortOrder.ASC): "p.skill_min asc, lower(c.period) asc, p.id",
    (BoardSort.SKILL, SortOrder.DESC): "p.skill_min desc, lower(c.period) asc, p.id",
}


class SqlBoardRepository(SqlPostRepository):
    """The post rows of SqlPostRepository (claim, court, host name, images), searched."""

    def search(self, query: BoardQuery) -> list[PostRecord]:
        conditions = list(_ACCEPTING)
        params: dict[str, object] = {"now": query.now}
        for name, condition in _FILTERS.items():
            value = getattr(query, name)
            if value is not None:
                conditions.append(condition)
                params[name] = int(value) if name == "skill" else value
        statement = text(
            f"{_SELECT_POSTS} where {' and '.join(conditions)}"
            f" order by {_ORDER_BY[query.sort, query.order]}"
        )
        return self._with_images(self._connection.execute(statement, params).all())
