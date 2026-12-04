"""SupabaseImageStore: request shape and error mapping, with HTTP replaced by a fake.

The responses are the ones the local Supabase Storage returned for each case (upload 200,
delete 200 with the removed objects, 415 invalid_mime_type for a GIF).
"""

from collections.abc import Callable

import httpx
import pytest

from app.adapters.image_store import SupabaseImageStore
from app.services.ports import ImageStoreError


@pytest.fixture
def store(make_settings) -> SupabaseImageStore:
    return SupabaseImageStore(
        make_settings(supabase_url="http://storage.test/", supabase_service_role_key="eyJlegacy")
    )


def fake_http(
    monkeypatch: pytest.MonkeyPatch, responder: Callable[[], httpx.Response]
) -> list[dict]:
    calls: list[dict] = []

    def post(url: str, **kwargs: object) -> httpx.Response:
        calls.append({"method": "POST", "url": url, **kwargs})
        return responder()

    def request(method: str, url: str, **kwargs: object) -> httpx.Response:
        calls.append({"method": method, "url": url, **kwargs})
        return responder()

    monkeypatch.setattr(httpx, "post", post)
    monkeypatch.setattr(httpx, "request", request)
    return calls


def test_upload_sends_the_bytes_without_overwriting(
    store: SupabaseImageStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls = fake_http(monkeypatch, lambda: httpx.Response(200, json={"Key": "post-images/x"}))
    store.upload("posts/abc.png", b"\x89PNG", "image/png")
    [call] = calls
    assert call["url"] == "http://storage.test/storage/v1/object/post-images/posts/abc.png"
    assert call["content"] == b"\x89PNG"
    assert call["headers"] == {
        "apikey": "eyJlegacy",
        "Authorization": "Bearer eyJlegacy",  # legacy JWT keys are also sent as bearer
        "Content-Type": "image/png",
        "x-upsert": "false",
    }


def test_new_style_keys_are_sent_as_apikey_only(
    make_settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    store = SupabaseImageStore(
        make_settings(supabase_url="http://storage.test", supabase_service_role_key="sb_secret_x")
    )
    calls = fake_http(monkeypatch, lambda: httpx.Response(200, json=[]))
    store.delete(["posts/a.jpg"])
    assert calls[0]["headers"] == {"apikey": "sb_secret_x"}


def test_delete_removes_objects_by_prefix(
    store: SupabaseImageStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls = fake_http(monkeypatch, lambda: httpx.Response(200, json=[{"name": "posts/a.jpg"}]))
    store.delete(["posts/a.jpg", "posts/b.png"])
    assert (calls[0]["method"], calls[0]["url"]) == (
        "DELETE",
        "http://storage.test/storage/v1/object/post-images",
    )
    assert calls[0]["json"] == {"prefixes": ["posts/a.jpg", "posts/b.png"]}


def test_deleting_nothing_sends_no_request(
    store: SupabaseImageStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls = fake_http(monkeypatch, lambda: httpx.Response(500))
    store.delete([])
    assert calls == []


@pytest.mark.parametrize(
    "response",
    [
        httpx.Response(415, json={"statusCode": "415", "error": "invalid_mime_type"}),
        httpx.Response(409, json={"error": "Duplicate"}),
        httpx.Response(503, text="<html>"),
    ],
)
def test_upload_errors_become_image_store_errors(
    store: SupabaseImageStore, monkeypatch: pytest.MonkeyPatch, response: httpx.Response
) -> None:
    fake_http(monkeypatch, lambda: response)
    with pytest.raises(ImageStoreError):
        store.upload("posts/x.png", b"\x89PNG", "image/png")


def test_delete_errors_become_image_store_errors(
    store: SupabaseImageStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake_http(monkeypatch, lambda: httpx.Response(400, json={"error": "invalid"}))
    with pytest.raises(ImageStoreError):
        store.delete(["posts/x.png"])


def test_network_failures_become_image_store_errors(
    store: SupabaseImageStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    def unreachable() -> httpx.Response:
        raise httpx.ConnectError("unreachable")

    fake_http(monkeypatch, unreachable)
    with pytest.raises(ImageStoreError):
        store.upload("posts/x.png", b"\x89PNG", "image/png")
    with pytest.raises(ImageStoreError):
        store.delete(["posts/x.png"])


def test_missing_configuration_is_an_image_store_error(make_settings) -> None:
    store = SupabaseImageStore(make_settings())  # no URL, no key
    with pytest.raises(ImageStoreError, match="not configured"):
        store.upload("posts/x.png", b"\x89PNG", "image/png")
