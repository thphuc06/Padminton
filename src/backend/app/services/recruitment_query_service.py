"""RecruitmentQueryService: the public recruitment board (PA3 Section 4.2.4; F07: UC-09;
FR-36-FR-38; BR-16, BR-19).

Reading only: a search changes nothing. Court and recruitment statuses are derived from the
stored facts and server time on every read, with no background job (PA3 DG-02). The post
details of UC-09 step 5 are read with RecruitmentService.get_post (GET /posts/{id}).
"""

from app.core.clock import Clock
from app.domain.actor import Actor
from app.domain.recruitment import RecruitmentStatus, post_state
from app.domain.recruitment_board import (
    BoardFilter,
    BoardSort,
    SortOrder,
    build_board_query,
)
from app.services.ports import BoardRepository
from app.services.recruitment_service import PostView


class RecruitmentQueryService:
    def __init__(self, posts: BoardRepository, clock: Clock) -> None:
        self._posts = posts
        self._clock = clock

    def search(
        self,
        actor: Actor | None,
        filters: BoardFilter,
        sort: BoardSort = BoardSort.START,
        order: SortOrder = SortOrder.ASC,
    ) -> list[PostView]:
        """The posts accepting requests that match every filter, in the chosen order.

        The query narrows the posts in the database; post_state, the one statement of BR-19,
        then decides by the same server time whether each of them is still Recruiting.
        """
        now = self._clock.now()
        query = build_board_query(filters, sort, order, now)
        views = []
        for post in self._posts.search(query):
            state = post_state(post, now)
            if state.recruitment is RecruitmentStatus.RECRUITING:
                is_host = actor is not None and actor.account_id == post.host_id
                views.append(PostView(post=post, state=state, is_host=is_host))
        return views
