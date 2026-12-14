"""Multipart media upload workflow for a creator-facing service."""
from __future__ import annotations

import json
import os
import time
import urllib.request
from dataclasses import dataclass
from typing import Any, Callable


class InfraiError(RuntimeError):
    def __init__(self, code: str, detail: Any, status: int):
        super().__init__(f"{code}: {detail}")
        self.code, self.detail, self.status = code, detail, status


@dataclass(frozen=True)
class MediaUploadRequest:
    bucket: str
    key: str
    size_bytes: int
    part_size: int = 8 * 1024 * 1024
    content_type: str = "video/mp4"


@dataclass(frozen=True)
class UploadPlan:
    upload_id: str
    part_numbers: tuple[int, ...]
    key: str


class InfraiStorage:
    """Small REST surface; every call decodes the business envelope first."""

    def __init__(self, api_key: str | None = None, opener: Callable[..., Any] | None = None):
        self.api_key = api_key or os.environ["INFRAI_API_KEY"]
        self.opener = opener or urllib.request.urlopen
        self.base_url = "https://api.infrai.cc"

    def _call(self, method: str, path: str, body: dict[str, Any] | None = None) -> Any:
        payload = None if body is None else json.dumps(body).encode()
        request = urllib.request.Request(
            self.base_url + path,
            data=payload,
            method=method,
            headers={"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"},
        )
        for attempt in range(4):
            try:
                response = self.opener(request)
                status = getattr(response, "status", 200)
                envelope = json.loads(response.read().decode())
                if not envelope.get("ok"):
                    error = envelope.get("error") or {}
                    raise InfraiError(error.get("code", "REQUEST_REJECTED"), error, status)
                return envelope.get("data")
            except InfraiError:
                raise
            except Exception:
                if attempt == 3:
                    raise
                time.sleep(2**attempt)

    def create_bucket(self, name: str) -> Any:
        return self._call("POST", "/v1/storage/bucket/create", {"name": name})

    def create_multipart(self, bucket: str, key: str, content_type: str) -> Any:
        return self._call("POST", f"/v1/storage/multipart/create/{bucket}", {"key": key, "content_type": content_type})

    def presign_part(self, upload_id: str, part_number: int) -> Any:
        return self._call(
            "POST",
            f"/v1/storage/multipart/presign_part/{upload_id}/{part_number}",
            {"upload_id": upload_id, "part_number": part_number},
        )

    def complete_multipart(self, upload_id: str, parts: list[dict[str, Any]]) -> Any:
        return self._call("POST", f"/v1/storage/multipart/complete/{upload_id}", {"parts": parts})


def build_upload_plan(request: MediaUploadRequest, storage: InfraiStorage) -> UploadPlan:
    """Create the upload and expose the exact part count to the media worker."""
    storage.create_bucket(request.bucket)
    created = storage.create_multipart(request.bucket, request.key, request.content_type)
    upload_id = created["upload_id"]
    count = max(1, (request.size_bytes + request.part_size - 1) // request.part_size)
    return UploadPlan(upload_id, tuple(range(1, count + 1)), request.key)


def finish_upload(plan: UploadPlan, storage: InfraiStorage, etags: list[str]) -> Any:
    parts = [{"part_number": number, "etag": etag} for number, etag in zip(plan.part_numbers, etags)]
    if len(parts) != len(plan.part_numbers):
        raise ValueError("an etag is required for every uploaded part")
    return storage.complete_multipart(plan.upload_id, parts)


# The canonical workflow starts at infrai.storage.multipart.create.
