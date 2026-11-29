"""Thin requests/httpx session that calls the completion endpoints directly.

The server-side adjudication (422 for a missing required attachment, 403 for a
non-assignee, 409 for double completion) can only be proven by bypassing the page and
calling the API with each member's own login. These helpers do exactly that.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

import httpx

REPO_ROOT = Path(__file__).resolve().parents[2]
GIFT_JPEG = REPO_ROOT / "tests" / "fixtures" / "gift-package-200k.jpg"


class SopApiClient:
    def __init__(self, base_url: str, token: str) -> None:
        self.base_url = base_url.rstrip("/")
        self.token = token

    def _client(self) -> httpx.Client:
        return httpx.Client(
            base_url=self.base_url,
            timeout=30.0,
            headers={"Authorization": "Bearer " + self.token},
        )

    def get_instance(self, instance_id: str) -> httpx.Response:
        with self._client() as client:
            return client.get(f"/api/sop/instances/{instance_id}")

    def complete_step(self, instance_id: str, seq: int, text_record: str | None = None) -> httpx.Response:
        body: dict[str, Any] = {}
        if text_record is not None:
            body["text_record"] = text_record
        with self._client() as client:
            return client.post(f"/api/sop/instances/{instance_id}/steps/{seq}/complete", json=body)

    def upload_attachment(self, instance_id: str, seq: int, path: Path | None = None) -> httpx.Response:
        target = path or GIFT_JPEG
        with self._client() as client:
            with open(target, "rb") as handle:
                files = {"file": (target.name, handle, "image/jpeg")}
                return client.post(f"/api/sop/instances/{instance_id}/steps/{seq}/attachments", files=files)

    def list_attachments(self, instance_id: str, seq: int) -> httpx.Response:
        with self._client() as client:
            return client.get(f"/api/sop/instances/{instance_id}/steps/{seq}/attachments")

    def download_bytes(self, file_id: str) -> httpx.Response:
        with self._client() as client:
            return client.get(f"/api/files/{file_id}/download")

    def timeline(self, instance_id: str) -> httpx.Response:
        with self._client() as client:
            return client.get("/api/timeline", params={"instance_id": instance_id})
