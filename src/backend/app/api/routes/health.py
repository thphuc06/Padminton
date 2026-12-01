"""Health check (PA3 DG-05): used by Render, the deploy smoke check and before test sessions.

It never touches authentication or the database, so it answers as soon as the container is up.
"""

from fastapi import APIRouter, Request

router = APIRouter(tags=["health"])


@router.get("/health")
def health(request: Request) -> dict[str, str | None]:
    settings = request.app.state.settings
    return {"status": "ok", "commit": settings.git_commit}
