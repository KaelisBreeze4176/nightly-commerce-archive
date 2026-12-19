import json
import os
import time
from dataclasses import dataclass
from email.message import Message
from typing import Any, Callable
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen


class InfraiError(RuntimeError):
    def __init__(self, code: str, detail: dict[str, Any], status_code: int) -> None:
        super().__init__(f"{code}: {detail.get('message', 'request rejected')}")
        self.code = code
        self.detail = detail
        self.status_code = status_code


@dataclass(frozen=True)
class RawResponse:
    status: int
    headers: Message
    body: bytes


Transport = Callable[[Request], RawResponse]


def _urlopen_transport(request: Request) -> RawResponse:
    try:
        with urlopen(request, timeout=30) as response:
            return RawResponse(response.status, response.headers, response.read())
    except HTTPError as exc:
        return RawResponse(exc.code, exc.headers, exc.read())
    except URLError as exc:
        raise RuntimeError(f"Infrai transport error: {exc.reason}") from exc


class InfraiStorage:
    """Small REST client for the two storage operations this service uses."""

    def __init__(
        self,
        api_key: str,
        base_url: str = "https://api.infrai.cc",
        transport: Transport = _urlopen_transport,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.transport = transport
        self.sleep = sleep

    @classmethod
    def from_env(cls) -> "InfraiStorage":
        api_key = os.environ.get("INFRAI_API_KEY")
        if not api_key:
            raise RuntimeError("Set INFRAI_API_KEY before starting the service")
        return cls(api_key=api_key, base_url="https://api.infrai.cc")

    def create_bucket(self, name: str) -> dict[str, Any]:
        # storage.bucket.create
        return self._call("POST", "/v1/storage/bucket/create", {"name": name})

    def presign_put(
        self,
        bucket: str,
        key: str,
        *,
        content_type: str,
        max_bytes: int,
        idempotency_key: str,
    ) -> str:
        # storage.object.presign
        path = (
            "/v1/storage/object/presign/"
            f"{quote(bucket, safe='')}/{quote(key, safe='/')}"
        )
        data = self._call(
            "POST",
            path,
            {
                "op": "put",
                "expires_seconds": 600,
                "content_type": content_type,
                "max_bytes": max_bytes,
                "idempotency_key": idempotency_key,
            },
        )
        return str(data["url"])

    def upload_signed(self, url: str, content: bytes, content_type: str) -> None:
        for attempt in range(4):
            request = Request(
                url,
                data=content,
                headers={"Content-Type": content_type},
                method="PUT",
            )
            response = self.transport(request)
            if response.status == 429 and attempt < 3:
                retry_after = response.headers.get("Retry-After")
                delay = float(retry_after) if retry_after else float(2**attempt)
                self.sleep(delay)
                continue
            if 200 <= response.status < 300:
                return
            raise RuntimeError(f"Signed upload returned HTTP {response.status}")
        raise RuntimeError("Signed upload retry attempts exhausted")

    def _call(self, method: str, path: str, body: dict[str, Any]) -> dict[str, Any]:
        encoded = json.dumps(body, separators=(",", ":")).encode("utf-8")
        for attempt in range(4):
            request = Request(
                self.base_url + path,
                data=encoded,
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                },
                method=method,
            )
            response = self.transport(request)
            try:
                envelope = json.loads(response.body)
            except (json.JSONDecodeError, UnicodeDecodeError) as exc:
                raise RuntimeError(
                    f"Infrai returned an invalid envelope (HTTP {response.status})"
                ) from exc

            if response.status == 429 and attempt < 3:
                retry_after = response.headers.get("Retry-After")
                delay = float(retry_after) if retry_after else float(2**attempt)
                self.sleep(delay)
                continue

            if response.status >= 500:
                raise RuntimeError(f"Infrai transport response was HTTP {response.status}")
            if not envelope.get("ok"):
                detail = envelope.get("error") or {}
                raise InfraiError(
                    str(detail.get("code", "REQUEST_REJECTED")),
                    detail,
                    response.status,
                )
            return dict(envelope.get("data") or {})
        raise RuntimeError("Retry attempts exhausted")
