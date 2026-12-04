"""The request transaction ends before the response is sent (src/backend/README.md).

A client must never read a success status for a change that was not committed (UC-13 E1,
NFR-08). The engine here is a stub whose commit fails, so no database is needed.
"""

from collections.abc import Iterator
from contextlib import contextmanager

from fastapi.testclient import TestClient

from app.api.deps import DbConnection
from app.core.config import Settings
from app.main import create_app


class _FailingCommitEngine:
    @contextmanager
    def begin(self) -> Iterator[object]:
        yield object()
        raise RuntimeError("commit failed")


def test_a_failed_commit_is_not_answered_with_success() -> None:
    app = create_app(Settings(_env_file=None))  # type: ignore[call-arg]
    app.state.engine = _FailingCommitEngine()

    @app.post("/_probe/write")
    def write(connection: DbConnection) -> None:
        pass

    with TestClient(app, raise_server_exceptions=False) as client:
        assert client.post("/_probe/write").status_code == 500
