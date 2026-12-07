"""F07 Recruitment board filtering and sorting: UC-09 (FR-36-FR-38). Public: no log-in needed.

GET /posts returns only the posts accepting requests (BR-19), each in the same public shape as
GET /posts/{id}: the fields of BR-16, never a phone number or an e-mail address (NFR-15).
"""

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.api.deps import OptionalActor, get_recruitment_query_service
from app.api.routes.posts import PostOut
from app.domain.recruitment_board import BoardFilter, BoardSort, SortOrder
from app.services.recruitment_query_service import RecruitmentQueryService

router = APIRouter(tags=["posts"])

RecruitmentQueryServiceDep = Annotated[
    RecruitmentQueryService, Depends(get_recruitment_query_service)
]


@router.get("/posts")
def search_posts(
    actor: OptionalActor,
    board: RecruitmentQueryServiceDep,
    skill: Annotated[int | None, Query(description="Level 1-5 the post must accept")] = None,
    day: Annotated[date | None, Query(alias="date", description="YYYY-MM-DD, venue time")] = None,
    start_from: Annotated[str | None, Query(description="Earliest start, HH:MM")] = None,
    start_to: Annotated[str | None, Query(description="Latest start, HH:MM, included")] = None,
    sort: BoardSort = BoardSort.START,
    order: SortOrder = SortOrder.ASC,
) -> list[PostOut]:
    """UC-09: the recruitment board, filtered with AND and sorted (FR-36-FR-38).

    Without filters: every post accepting requests, the earliest session first.
    """
    filters = BoardFilter(skill=skill, day=day, start_from=start_from, start_to=start_to)
    return [PostOut.of(view) for view in board.search(actor, filters, sort, order)]
