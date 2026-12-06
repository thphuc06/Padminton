"""RecruitmentService with in-memory fakes (UC-08, UC-18; FR-30-FR-35; BR-07, BR-09, BR-17,
BR-18, BR-22; AC-26-AC-34; NFR-03, NFR-11). Each call gets a fresh UnitOfWork, as a request does.
"""

import logging
from collections.abc import Callable
from dataclasses import dataclass
from uuid import uuid4

import pytest

from app.core.clock import FrozenClock
from app.domain.access_policy import AccessPolicy
from app.domain.actor import Actor
from app.domain.enums import (
    ClaimKind,
    ClaimStatus,
    CourtStatus,
    JoinRequestStatus,
    Role,
    SkillLevel,
)
from app.domain.errors import (
    Forbidden,
    HoldLimitReached,
    IntervalTaken,
    InvalidInput,
    NotFound,
    PostNotEditable,
    SaveFailed,
    UnsupportedImageType,
)
from app.domain.policy_parameters import DEFAULT_POLICY
from app.domain.recruitment import PostCourtStatus, RecruitmentStatus, SkillRange
from app.domain.venue import Court
from app.services.claim_service import ClaimService
from app.services.recruitment_service import RecruitmentService
from tests.unit.fakes import (
    FakeClaimStore,
    FakeCourts,
    FakeImageStore,
    FakePostRepository,
    FakeUnitOfWork,
    FakeVenues,
    StoredRequest,
)
from tests.unit.test_schedule_rules import VENUE, at

HOST = Actor(uuid4(), Role.PLAYER)
OTHER = Actor(uuid4(), Role.PLAYER)
ADMIN = Actor(uuid4(), Role.ADMIN)
COURTS = [
    Court(1, "Court 1", None, CourtStatus.ACTIVE),
    Court(2, "Court 2", None, CourtStatus.ACTIVE),
    Court(3, "Court 3", None, CourtStatus.ACTIVE),
]
JPEG = b"\xff\xd8\xff\xe0" + b"j" * 64
PNG = b"\x89PNG\r\n\x1a\n" + b"p" * 64
FIELDS = {
    "title": "Friday doubles",
    "description": None,
    "skill_min": 3,
    "skill_max": 5,
    "host_group_headcount": 4,
    "additional_places": 2,
}


@dataclass
class World:
    clock: FrozenClock
    venues: FakeVenues
    claims: FakeClaimStore
    posts: FakePostRepository
    images: FakeImageStore
    service: Callable[[], tuple[RecruitmentService, FakeUnitOfWork]]


@pytest.fixture
def world(frozen_clock: FrozenClock) -> World:
    claims = FakeClaimStore()
    courts = FakeCourts(COURTS)
    venues = FakeVenues(VENUE)
    posts = FakePostRepository(
        claims, courts, {HOST.account_id: "Lan Anh", OTHER.account_id: "Minh Khoa"}
    )
    images = FakeImageStore()

    def service() -> tuple[RecruitmentService, FakeUnitOfWork]:
        uow = FakeUnitOfWork(existing_posts=posts.ids)
        claim_service = ClaimService(venues, courts, claims, uow, DEFAULT_POLICY)
        return (
            RecruitmentService(
                posts,
                claim_service,
                claims,
                venues,
                images,
                uow,
                AccessPolicy(),
                frozen_clock,
                DEFAULT_POLICY,
            ),
            uow,
        )

    return World(frozen_clock, venues, claims, posts, images, service)


def create(
    world: World,
    *,
    actor: Actor = HOST,
    court: int = 2,
    start: int = 19,
    end: int = 21,
    images: tuple[bytes, ...] = (),
    **fields: object,
):
    service, _ = world.service()
    return service.create_post(actor, court, at(start), at(end), {**FIELDS, **fields}, images)


def nothing_written(world: World) -> bool:
    return not world.claims.rows and not world.posts.posts and not world.images.objects


# --- UC-08 create -----------------------------------------------------------------------------


def test_ac26_post_and_hold_are_created_together(world: World) -> None:
    # TC-77
    service, uow = world.service()
    view = service.create_post(HOST, 2, at(19), at(21), FIELDS, [JPEG, PNG])

    assert uow.locks == ["venue:share", f"account:{HOST.account_id}"]
    [hold] = world.claims.rows
    assert (hold.kind, hold.status, hold.owner_id) == (
        ClaimKind.TEMPORARY_HOLD,
        ClaimStatus.ACTIVE,
        HOST.account_id,
    )
    assert hold.expires_at == at(13)  # min(10:00 + 48 h, 19:00 - 6 h)

    post = view.post
    assert (post.planned_total, post.remaining, post.approved_headcount) == (6, 2, 0)
    assert (view.state.court, view.state.recruitment) == (
        PostCourtStatus.HELD,
        RecruitmentStatus.RECRUITING,
    )
    assert view.is_host and post.host_name == "Lan Anh" and post.court_name == "Court 2"
    assert post.created_at == world.clock.now()
    assert [(i.position, i.path.rsplit(".", 1)[1]) for i in post.images] == [(1, "jpg"), (2, "png")]
    assert all(i.path.startswith("posts/") for i in post.images)
    assert {path: kind for path, (_, kind) in world.images.objects.items()} == {
        post.images[0].path: "image/jpeg",
        post.images[1].path: "image/png",
    }


def test_a_post_without_images_is_valid(world: World) -> None:
    view = create(world)
    assert view.post.images == () and world.images.upload_calls == 0


def test_only_players_create_posts(world: World) -> None:
    with pytest.raises(Forbidden):
        create(world, actor=ADMIN)
    assert nothing_written(world)


def test_invalid_fields_take_no_lock_and_write_nothing(world: World) -> None:
    service, uow = world.service()
    with pytest.raises(InvalidInput):
        service.create_post(HOST, 2, at(19), at(21), {**FIELDS, "title": ""}, [])
    assert uow.locks == [] and nothing_written(world)


def test_ac27f_an_invalid_image_rejects_the_whole_post(world: World) -> None:
    with pytest.raises(UnsupportedImageType):
        create(world, images=(JPEG, b"GIF89a-not-an-allowed-type"))
    assert nothing_written(world)  # no post, no hold, no object (NFR-03)


def test_ac30_a_third_valid_hold_is_rejected(world: World) -> None:
    # TC-55
    create(world, court=1)
    create(world, court=2)
    with pytest.raises(HoldLimitReached) as error:
        create(world, court=3)
    assert error.value.code == "hold_limit_reached"
    assert len(world.claims.rows) == 2 and len(world.posts.posts) == 2


def test_an_expired_hold_does_not_count_towards_the_limit(world: World) -> None:
    create(world, court=1)
    create(world, court=2)
    world.claims.rows[0].expires_at = at(10)  # the first hold reaches its deadline now
    assert create(world, court=3).post.court_id == 3


def test_ac28_an_occupied_interval_is_rejected_without_writing(world: World) -> None:
    create(world, actor=OTHER)
    with pytest.raises(IntervalTaken):
        create(world, start=20, end=21, images=(PNG,))
    assert len(world.posts.posts) == 1 and world.images.upload_calls == 0


@pytest.mark.parametrize(
    ("start", "end", "expected"),
    [
        (9, 10, ("start", "in_past")),
        (16, 17, ("start", "hold_window_too_short")),  # deadline 10:00: no hold time left
    ],
)
def test_interval_and_hold_window_errors_write_nothing(
    world: World, start: int, end: int, expected: tuple[str, str]
) -> None:
    with pytest.raises(InvalidInput) as error:
        create(world, start=start, end=end)
    assert [(f.field, f.code) for f in error.value.fields] == [expected]
    assert nothing_written(world)


def test_a_storage_failure_deletes_what_was_uploaded(world: World) -> None:
    world.images.fail_upload_at = 2
    with pytest.raises(SaveFailed):
        create(world, images=(JPEG, PNG))
    assert world.images.objects == {}
    assert len(world.images.deleted) == 1  # the first image, uploaded before the failure


def test_a_failed_first_upload_leaves_nothing_to_delete(world: World) -> None:
    world.images.fail_upload_at = 1
    with pytest.raises(SaveFailed):
        create(world, images=(JPEG,))
    assert world.images.objects == {} and world.images.deleted == []


def test_a_database_failure_after_upload_deletes_the_uploads(world: World) -> None:
    world.posts.fail_insert_images = True
    with pytest.raises(RuntimeError):
        create(world, images=(JPEG,))
    assert world.images.objects == {}


def test_a_failed_cleanup_is_logged_and_the_first_error_is_kept(
    world: World, caplog: pytest.LogCaptureFixture
) -> None:
    world.images.fail_upload_at = 2
    world.images.fail_delete = True
    with caplog.at_level(logging.WARNING), pytest.raises(SaveFailed):
        create(world, images=(JPEG, PNG))
    # The log names the object left in the bucket, so it can be deleted by hand.
    [leftover] = world.images.objects
    assert f"after a failure: ['{leftover}']" in caplog.text


# --- hold preview (M-03) ----------------------------------------------------------------------


def test_the_preview_shows_the_server_deadline_and_price(world: World) -> None:
    create(world, court=1)
    service, uow = world.service()
    preview = service.preview_hold(HOST, 2, at(19), at(21))
    assert (preview.expires_at, preview.total_price) == (at(13), 300_000)  # 2 peak slots
    assert (preview.valid_holds, preview.hold_limit) == (1, 2)
    assert uow.locks == ["venue:share"]
    assert len(world.claims.rows) == 1  # nothing was written


def test_the_preview_reports_interval_and_window_problems(world: World) -> None:
    service, _ = world.service()
    with pytest.raises(InvalidInput):
        service.preview_hold(HOST, 2, at(16), at(17))
    with pytest.raises(Forbidden):
        world.service()[0].preview_hold(ADMIN, 2, at(19), at(21))


def test_the_preview_needs_a_configured_venue(world: World) -> None:
    world.venues.venue = None
    with pytest.raises(NotFound):
        world.service()[0].preview_hold(HOST, 2, at(19), at(21))


# --- reading ----------------------------------------------------------------------------------


def test_guests_and_other_players_read_a_post_but_are_not_its_host(world: World) -> None:
    post_id = create(world).post.id
    service, _ = world.service()
    assert service.get_post(None, post_id).is_host is False
    assert service.get_post(OTHER, post_id).is_host is False
    assert service.get_post(HOST, post_id).is_host is True
    with pytest.raises(NotFound):
        service.get_post(None, 999)


def test_statuses_are_evaluated_at_read_time(world: World) -> None:
    post_id = create(world).post.id
    world.clock.set(at(13))  # AC-29: the hold deadline
    view = world.service()[0].get_post(None, post_id)
    assert (view.state.court, view.state.recruitment) == (
        PostCourtStatus.HOLD_EXPIRED,
        RecruitmentStatus.CLOSED,
    )


def test_hosts_list_only_their_own_posts(world: World) -> None:
    create(world, court=1, start=17, end=18)  # hold until 11:00
    create(world, court=2)
    create(world, actor=OTHER, court=3)
    views = world.service()[0].list_own_posts(HOST)
    assert [v.post.court_id for v in views] == [2, 1]  # latest session first
    assert all(v.is_host for v in views)
    with pytest.raises(Forbidden):
        world.service()[0].list_own_posts(ADMIN)


# --- UC-18 edit -------------------------------------------------------------------------------


def edit(
    world: World,
    post_id: int,
    changes: dict[str, object] | None = None,
    *,
    actor: Actor = HOST,
    images: tuple[bytes, ...] = (),
    remove: tuple[int, ...] = (),
):
    service, uow = world.service()
    result = service.edit_post(actor, post_id, changes or {}, images, remove)
    return result, uow


def add_request(
    world: World, post_id: int, status: JoinRequestStatus, skill: int, group: tuple[int, int]
) -> StoredRequest:
    request = StoredRequest(len(world.posts.requests) + 1, post_id, status, skill, *group)
    world.posts.requests.append(request)
    return request


def test_ac31_more_places_and_a_new_image_are_saved_together(world: World) -> None:
    # TC-88
    view = create(world, images=(JPEG,))
    world.posts.posts[view.post.id].approved_headcount = 1
    world.clock.set(at(11))

    result, uow = edit(world, view.post.id, {"additional_places": 3}, images=(PNG,))

    post = result.view.post
    assert uow.locks == [f"post:{view.post.id}"]
    assert (post.planned_total, post.remaining) == (7, 2)
    assert [i.position for i in post.images] == [1, 2]
    assert post.updated_at == at(11)
    assert post.claim.expires_at == at(13)  # AC-30: editing never moves the deadline
    assert result.removed_paths == ()


def test_removed_images_are_reported_for_deletion_after_commit(world: World) -> None:
    view = create(world, images=(JPEG, PNG))
    first, second = view.post.images
    result, _ = edit(world, view.post.id, images=(JPEG, PNG), remove=(first.id,))
    assert result.removed_paths == (first.path,)
    assert first.path in world.images.objects  # deleted by the API after the commit
    assert [(i.position, i.id == second.id) for i in result.view.post.images] == [
        (1, False),
        (2, True),
        (3, False),
    ]


def test_an_edit_cannot_exceed_three_images(world: World) -> None:
    view = create(world, images=(JPEG, PNG))
    with pytest.raises(InvalidInput) as error:
        edit(world, view.post.id, images=(JPEG, PNG))
    assert [(f.field, f.code) for f in error.value.fields] == [("images", "too_many")]


def test_only_the_posts_own_images_can_be_removed(world: World) -> None:
    view = create(world, images=(JPEG,))
    with pytest.raises(InvalidInput) as error:
        edit(world, view.post.id, remove=(view.post.images[0].id + 100,))
    assert error.value.fields[0].field == "remove_image_ids"


def test_a_failed_upload_during_an_edit_deletes_the_new_objects(world: World) -> None:
    view = create(world)
    world.images.fail_upload_at = 2
    with pytest.raises(SaveFailed):
        edit(world, view.post.id, images=(JPEG, PNG))
    assert world.images.objects == {}


@pytest.mark.parametrize("actor", [OTHER, ADMIN])
def test_only_the_host_can_edit(world: World, actor: Actor) -> None:
    view = create(world)
    with pytest.raises(Forbidden):
        edit(world, view.post.id, {"title": "Mine now"}, actor=actor)
    assert world.posts.posts[view.post.id].details.title == "Friday doubles"


def test_editing_a_missing_post_is_not_found(world: World) -> None:
    with pytest.raises(NotFound):
        edit(world, 42, {"title": "x"})


def test_a_post_whose_hold_expired_cannot_be_edited(world: World) -> None:
    view = create(world)
    world.clock.set(at(13))
    with pytest.raises(PostNotEditable):
        edit(world, view.post.id, {"title": "Too late"})


def test_ac33_pending_requests_outside_the_new_range_become_invalid(world: World) -> None:
    # TC-57
    view = create(world)  # accepts [3, 5]
    world.posts.posts[view.post.id].approved_headcount = 1
    approved = add_request(world, view.post.id, JoinRequestStatus.APPROVED, 3, (3, 3))
    average = add_request(world, view.post.id, JoinRequestStatus.PENDING, 3, (3, 3))
    group_below = add_request(world, view.post.id, JoinRequestStatus.PENDING, 4, (3, 4))
    inside = add_request(world, view.post.id, JoinRequestStatus.PENDING, 5, (4, 5))
    world.clock.set(at(11))

    result, _ = edit(world, view.post.id, {"skill_min": 4})

    assert result.view.post.details.skill == SkillRange(SkillLevel.ABOVE_AVERAGE, SkillLevel.GOOD)
    assert approved.status is JoinRequestStatus.APPROVED  # Approved participants stay
    assert (average.status, average.decided_at) == (JoinRequestStatus.INVALID, at(11))
    assert group_below.status is JoinRequestStatus.INVALID  # its group range is outside
    assert inside.status is JoinRequestStatus.PENDING
    assert result.view.post.approved_headcount == 1  # q does not decrease


def test_fr46_an_edit_that_fills_the_post_invalidates_pending_requests(world: World) -> None:
    view = create(world, additional_places=3)
    world.posts.posts[view.post.id].approved_headcount = 2
    pending = add_request(world, view.post.id, JoinRequestStatus.PENDING, 3, (3, 3))
    result, _ = edit(world, view.post.id, {"additional_places": 2})
    assert result.view.state.recruitment is RecruitmentStatus.FULL
    assert pending.status is JoinRequestStatus.INVALID


def test_ac34_a_full_post_reopens_and_invalid_requests_stay_invalid(world: World) -> None:
    # TC-88 (AC-34)
    view = create(world)
    world.posts.posts[view.post.id].approved_headcount = 2
    invalid = add_request(world, view.post.id, JoinRequestStatus.INVALID, 3, (3, 3))
    result, _ = edit(world, view.post.id, {"additional_places": 3})
    assert result.view.state.recruitment is RecruitmentStatus.RECRUITING
    assert result.view.post.remaining == 1
    assert invalid.status is JoinRequestStatus.INVALID


def test_br18_a_linked_booking_headcount_grows_with_h_plus_q(world: World) -> None:
    view = create(world, additional_places=3)
    stored = world.posts.posts[view.post.id]
    stored.approved_headcount, stored.booking_headcount = 2, 6
    claim = world.claims.rows[0]  # F09 converted the hold into the linked booking
    claim.kind, claim.expires_at = ClaimKind.BOOKING, None

    result, _ = edit(world, view.post.id, {"host_group_headcount": 6})

    assert result.view.state.court is PostCourtStatus.COURT_SECURED
    assert stored.booking_headcount == 8


def test_an_empty_edit_changes_nothing(world: World) -> None:
    view = create(world)
    result, _ = edit(world, view.post.id)
    assert result.view.post.updated_at is None
    assert result.view.post.details == view.post.details
