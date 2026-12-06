"""SupabaseImageStore: post images in the post-images bucket of Supabase Storage (PA3 ImageStore,
Section 5.2.4; BR-17).

The bucket is public for reading (posts are public, BR-16) and has no storage policy, so only the
API, with the service-role key, writes or deletes objects. The bucket itself also refuses other
types than JPEG and PNG and objects over 5 MB; the API checks the files before uploading
(NFR-03). The API returns object paths; the web client builds the public URL from its own
Supabase URL, because the API may reach Supabase through another host name (e.g. inside Docker).
The service key is never logged.
"""

from collections.abc import Sequence

import httpx

from app.core.config import Settings
from app.services.ports import ImageStoreError

BUCKET = "post-images"
TIMEOUT_SECONDS = 30.0


class SupabaseImageStore:
    def __init__(self, settings: Settings) -> None:
        self._base_url = settings.supabase_url.rstrip("/")
        self._service_key = settings.supabase_service_role_key.get_secret_value()

    def _headers(self) -> dict[str, str]:
        if not self._base_url or not self._service_key:
            raise ImageStoreError("Supabase Storage is not configured")
        headers = {"apikey": self._service_key}
        if self._service_key.startswith("eyJ"):  # legacy JWT service_role key
            headers["Authorization"] = f"Bearer {self._service_key}"
        return headers

    def upload(self, path: str, data: bytes, content_type: str) -> None:
        headers = {**self._headers(), "Content-Type": content_type, "x-upsert": "false"}
        try:
            response = httpx.post(
                f"{self._base_url}/storage/v1/object/{BUCKET}/{path}",
                headers=headers,
                content=data,
                timeout=TIMEOUT_SECONDS,
            )
        except httpx.HTTPError as exc:
            raise ImageStoreError(type(exc).__name__) from None
        if response.status_code not in (200, 201):
            raise ImageStoreError(f"upload failed: HTTP {response.status_code}")

    def delete(self, paths: Sequence[str]) -> None:
        if not paths:
            return
        try:
            response = httpx.request(
                "DELETE",
                f"{self._base_url}/storage/v1/object/{BUCKET}",
                headers=self._headers(),
                json={"prefixes": list(paths)},
                timeout=TIMEOUT_SECONDS,
            )
        except httpx.HTTPError as exc:
            raise ImageStoreError(type(exc).__name__) from None
        if response.status_code != 200:
            raise ImageStoreError(f"delete failed: HTTP {response.status_code}")
