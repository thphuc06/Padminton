"""F06 Recruitment posts with court holds: UC-08 create, UC-18 edit, reading (FR-30-FR-35).

Creating and editing take multipart/form-data, because a post may carry up to three images
(BR-17). Form fields are snake_case like JSON bodies, and unknown fields are rejected with 422:
an edit cannot send court_id, start or end, so the court, time and hold deadline never change
(BR-22). Responses contain the host's display name only, never contact data (BR-16, NFR-15);
images are object paths in the public post-images bucket (the web client builds the URL).
"""

import logging
from datetime import datetime
from typing import Annotated

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    Form,
    Path,
    Query,
    Request,
    UploadFile,
    status,
)
from pydantic import AwareDatetime, BaseModel, ConfigDict

from app.api.deps import (
    CurrentActor,
    OptionalActor,
    get_current_actor,
    get_image_store,
    get_recruitment_service,
)
from app.domain.errors import FieldError, InvalidInput
from app.domain.recruitment import (
    MAX_IMAGE_BYTES,
    MAX_IMAGES,
    POST_FIELDS,
    PostCourtStatus,
    RecruitmentStatus,
)
from app.domain.timezone import BUSINESS_TZ
from app.services.ports import ImageStore, ImageStoreError
from app.services.recruitment_service import HoldPreview, PostView, RecruitmentService

logger = logging.getLogger(__name__)

router = APIRouter(tags=["posts"])

RecruitmentServiceDep = Annotated[RecruitmentService, Depends(get_recruitment_service)]
ImageStoreDep = Annotated[ImageStore, Depends(get_image_store)]


# --- Request bodies ---------------------------------------------------------------------------


class CreatePostForm(BaseModel):
    """UC-08: the interval chosen on G-02 and the post fields (FR-30). The post fields are
    optional here so the service reports every missing or invalid one at once (AC-27)."""

    model_config = ConfigDict(extra="forbid")

    court_id: int
    start: AwareDatetime
    end: AwareDatetime
    title: str | None = None
    description: str | None = None
    skill_min: int | None = None
    skill_max: int | None = None
    host_group_headcount: int | None = None
    additional_places: int | None = None
    images: list[UploadFile] = []


_FORM_MEDIA_TYPES = ("multipart/form-data", "application/x-www-form-urlencoded")


async def sent_form_fields(request: Request) -> frozenset[str]:
    """The names of the form fields the client actually sent, even with an empty value.

    FastAPI gives an empty form value the field's default, so "description=" could not be told
    apart from no description field. Starlette caches the parsed form, so this reads no body
    again. An edit uses it: an empty description clears it, an empty title is an error.

    Any other body (e.g. JSON) is refused: Starlette would read it as an empty form, and an
    edit sent as JSON would succeed without changing anything.
    """
    media_type = request.headers.get("content-type", "").partition(";")[0].strip().lower()
    if media_type not in _FORM_MEDIA_TYPES:
        raise InvalidInput(
            [FieldError("body", "form_data_required", "Send the post as multipart/form-data.")]
        )
    return frozenset((await request.form()).keys())


SentFormFields = Annotated[frozenset[str], Depends(sent_form_fields)]


class EditPostForm(BaseModel):
    """UC-18: send only the fields to change, new images and the ids of images to remove.

    A field sent empty counts as sent: description="" removes the description, while an empty
    title or number is reported as missing (FR-30)."""

    model_config = ConfigDict(extra="forbid")

    title: str | None = None
    description: str | None = None
    skill_min: int | None = None
    skill_max: int | None = None
    host_group_headcount: int | None = None
    additional_places: int | None = None
    images: list[UploadFile] = []
    remove_image_ids: list[int] = []


def read_images(files: list[UploadFile]) -> list[bytes]:
    """Read at most MAX_IMAGE_BYTES + 1 bytes of each file: enough to reject a larger one with
    413 (NFR-03) without loading it, and no more files than a post can hold."""
    if len(files) > MAX_IMAGES:
        raise InvalidInput([FieldError("images", "too_many", "A post has at most three images.")])
    return [upload.file.read(MAX_IMAGE_BYTES + 1) for upload in files]


# --- Responses --------------------------------------------------------------------------------


class CourtRef(BaseModel):
    id: int
    name: str


class HostRef(BaseModel):
    display_name: str  # BR-16: the host's name is public; contact data is not


class ImageOut(BaseModel):
    id: int
    position: int
    path: str  # object path in the post-images bucket


class PostOut(BaseModel):
    """FR-32: court status, recruitment status, hold deadline, N and r of a post."""

    id: int
    title: str
    description: str | None
    court: CourtRef
    start: datetime
    end: datetime
    skill_min: int
    skill_max: int
    host_group_headcount: int  # h
    additional_places: int  # a
    approved_headcount: int  # q
    planned_total: int  # N = h + a
    remaining: int  # r = a - q
    court_status: PostCourtStatus
    recruitment_status: RecruitmentStatus
    hold_expires_at: datetime | None  # null once the hold became a booking (F09)
    images: list[ImageOut]
    host: HostRef
    is_host: bool
    created_at: datetime
    updated_at: datetime | None

    @classmethod
    def of(cls, view: PostView) -> "PostOut":
        post = view.post

        def local(value: datetime | None) -> datetime | None:
            return value.astimezone(BUSINESS_TZ) if value is not None else None

        return cls(
            id=post.id,
            title=post.details.title,
            description=post.details.description,
            court=CourtRef(id=post.court_id, name=post.court_name),
            start=post.claim.start.astimezone(BUSINESS_TZ),
            end=post.claim.end.astimezone(BUSINESS_TZ),
            skill_min=int(post.details.skill.low),
            skill_max=int(post.details.skill.high),
            host_group_headcount=post.details.host_group_headcount,
            additional_places=post.details.additional_places,
            approved_headcount=post.approved_headcount,
            planned_total=post.planned_total,
            remaining=post.remaining,
            court_status=view.state.court,
            recruitment_status=view.state.recruitment,
            hold_expires_at=local(post.claim.expires_at),
            images=[ImageOut(id=i.id, position=i.position, path=i.path) for i in post.images],
            host=HostRef(display_name=post.host_name),
            is_host=view.is_host,
            created_at=post.created_at.astimezone(BUSINESS_TZ),
            updated_at=local(post.updated_at),
        )


class HoldPreviewOut(BaseModel):
    court_id: int
    start: datetime
    end: datetime
    expires_at: datetime  # BR-07: min(now + H, start - C), by the server clock
    total_price: int  # BR-05, VND; shown before publishing (M-03)
    valid_holds: int
    hold_limit: int  # L (BR-09)

    @classmethod
    def of(cls, preview: HoldPreview) -> "HoldPreviewOut":
        return cls(
            court_id=preview.court_id,
            start=preview.start.astimezone(BUSINESS_TZ),
            end=preview.end.astimezone(BUSINESS_TZ),
            expires_at=preview.expires_at.astimezone(BUSINESS_TZ),
            total_price=preview.total_price,
            valid_holds=preview.valid_holds,
            hold_limit=preview.hold_limit,
        )


# --- Endpoints --------------------------------------------------------------------------------


@router.post(
    "/posts",
    status_code=status.HTTP_201_CREATED,
    # The token first (401), then the body type; FastAPI reuses the actor for the parameter.
    dependencies=[Depends(get_current_actor), Depends(sent_form_fields)],
)
def create_post(
    form: Annotated[CreatePostForm, Form()], actor: CurrentActor, posts: RecruitmentServiceDep
) -> PostOut:
    """UC-08: create a recruitment post and hold its court interval together (FR-31)."""
    fields = {name: getattr(form, name) for name in POST_FIELDS}
    view = posts.create_post(
        actor, form.court_id, form.start, form.end, fields, read_images(form.images)
    )
    return PostOut.of(view)


@router.get("/holds/preview")
def preview_hold(
    actor: CurrentActor,
    posts: RecruitmentServiceDep,
    court_id: Annotated[int, Query(ge=1)],
    start: Annotated[AwareDatetime, Query()],
    end: Annotated[AwareDatetime, Query()],
) -> HoldPreviewOut:
    """M-03: the hold deadline and price a post on this interval would get now (BR-07)."""
    return HoldPreviewOut.of(posts.preview_hold(actor, court_id, start, end))


@router.get("/me/posts")
def list_own_posts(actor: CurrentActor, posts: RecruitmentServiceDep) -> list[PostOut]:
    """The posts the player hosts (M-05), latest session first."""
    return [PostOut.of(view) for view in posts.list_own_posts(actor)]


@router.get("/posts/{post_id}")
def read_post(
    post_id: Annotated[int, Path(ge=1)], actor: OptionalActor, posts: RecruitmentServiceDep
) -> PostOut:
    """Public post details (FR-32, BR-16); is_host tells the host's own view apart."""
    return PostOut.of(posts.get_post(actor, post_id))


def _delete_quietly(store: ImageStore, paths: tuple[str, ...]) -> None:
    try:
        store.delete(paths)
    except ImageStoreError:
        # The rows are already gone; the log names the objects so they can be deleted by hand
        # (the local reset empties the whole bucket).
        logger.warning("Could not delete removed post image(s) from storage: %s", list(paths))


@router.patch("/posts/{post_id}")
def edit_post(
    post_id: Annotated[int, Path(ge=1)],
    form: Annotated[EditPostForm, Form()],
    actor: CurrentActor,  # before the body type check: 401 comes first
    sent: SentFormFields,
    posts: RecruitmentServiceDep,
    store: ImageStoreDep,
    background: BackgroundTasks,
) -> PostOut:
    """UC-18: the host changes the permitted fields and images (FR-35, BR-22)."""
    changes = {name: getattr(form, name) for name in POST_FIELDS if name in sent}
    result = posts.edit_post(
        actor, post_id, changes, read_images(form.images), form.remove_image_ids
    )
    if result.removed_paths:
        # Background tasks run after the response, so after the transaction has committed.
        background.add_task(_delete_quietly, store, result.removed_paths)
    return PostOut.of(result.view)
