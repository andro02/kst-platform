"""The KST platform's HTTP API, as the MCP server uses it.

The server acts for one person: it sends their key (Account page on the
platform) as `Authorization: Token <key>`, so everything it uploads or runs
is stored under their account and can be seen on the web as well.
"""

from __future__ import annotations

import json
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

# (method, path, body bytes, headers) -> (status, body bytes)
Send = Callable[[str, str, bytes | None, dict[str, str]], tuple[int, bytes]]


class PlatformError(Exception):
    """The platform refused a request or did not answer."""

    def __init__(self, message: str, status: int | None = None, problems: list[str] | None = None) -> None:
        super().__init__(message)
        self.status = status
        self.problems = problems or []


def http_sender(base_url: str, timeout: float = 600) -> Send:
    """Send requests over HTTP to the platform at base_url."""

    def send(method: str, path: str, body: bytes | None, headers: dict[str, str]) -> tuple[int, bytes]:
        request = Request(base_url.rstrip("/") + path, data=body, method=method, headers=headers)
        try:
            with urlopen(request, timeout=timeout) as response:
                return response.status, response.read()
        except HTTPError as error:
            return error.code, error.read()
        except (URLError, TimeoutError, OSError) as error:
            reason = getattr(error, "reason", error)
            raise PlatformError(f"The KST platform does not answer at {base_url} ({reason}).") from error

    return send


@dataclass
class Platform:
    url: str
    token: str
    send: Send | None = None

    def __post_init__(self) -> None:
        if self.send is None:
            self.send = http_sender(self.url)

    def page(self, path: str) -> str:
        """Address of a page on the platform, for the person to open."""
        return self.url.rstrip("/") + path

    def _call(self, method: str, path: str, *, json_body: dict | None = None,
              body: bytes | None = None, content_type: str | None = None):
        headers = {"Accept": "application/json", "Authorization": f"Token {self.token}"}
        if json_body is not None:
            body = json.dumps(json_body).encode()
            content_type = "application/json"
        if content_type:
            headers["Content-Type"] = content_type
        status, raw = self.send(method, path, body, headers)
        try:
            payload = json.loads(raw or b"{}")
        except ValueError:
            payload = {"error": raw.decode(errors="replace")[:300]}
        if status >= 400:
            if status == 401:
                raise PlatformError("The platform refused the key: make a key on the Account page and set KST_PLATFORM_TOKEN.", 401)
            raise PlatformError(payload.get("error") or "The pipeline cannot run.", status, payload.get("problems"))
        return payload

    # --- reading ---------------------------------------------------------------------------
    def catalogue(self) -> list[dict]:
        return self._call("GET", "/api/catalogue")["categories"]

    def datasets(self) -> list[dict]:
        return self._call("GET", "/api/datasets")["datasets"]

    def runs(self) -> list[dict]:
        return self._call("GET", "/api/runs")["runs"]

    def run(self, run_id: str) -> dict:
        return self._call("GET", f"/api/runs/{run_id}")

    def saved_pipelines(self) -> list[dict]:
        return self._call("GET", "/api/pipelines/saved")["pipelines"]

    def saved_pipeline(self, pipeline_id: str) -> dict:
        return self._call("GET", f"/api/pipelines/saved/{pipeline_id}")

    def literature(self, topic: str = "", q: str = "", days: int | None = None, limit: int = 20) -> dict:
        from urllib.parse import urlencode

        query = {k: v for k, v in {"topic": topic, "q": q, "days": days, "limit": limit}.items() if v}
        return self._call("GET", "/api/literature?" + urlencode(query))

    # --- pipelines ---------------------------------------------------------------------------
    def options(self, steps: list, data: dict) -> list[dict]:
        return self._call("POST", "/api/pipelines/options", json_body={"steps": steps, "data": data})["options"]

    def check(self, spec: dict, data: dict) -> dict:
        return self._call("POST", "/api/pipelines/check", json_body={"spec": spec, "data": data})

    def start(self, spec: dict, data: dict) -> dict:
        return self._call("POST", "/api/runs", json_body={"spec": spec, "data": data})

    # --- data ----------------------------------------------------------------------------------
    def upload(self, name: str, filename: str, content: bytes, source: str = "MCP") -> dict:
        boundary = uuid.uuid4().hex
        parts = []
        for field, value in (("name", name), ("source", source)):
            parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{field}"\r\n\r\n{value}\r\n'.encode())
        parts.append((f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="{filename}"\r\n'
                      f"Content-Type: application/octet-stream\r\n\r\n").encode() + content + b"\r\n")
        parts.append(f"--{boundary}--\r\n".encode())
        return self._call("POST", "/api/datasets", body=b"".join(parts),
                          content_type=f"multipart/form-data; boundary={boundary}")
