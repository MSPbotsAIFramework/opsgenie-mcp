import asyncio
import json
from typing import Any

import httpx

from ._json import error_envelope

_TIMEOUT = httpx.Timeout(connect=5.0, read=30.0, write=10.0, pool=5.0)
_RETRYABLE_STATUS = {429, 500, 502, 503, 504}
_MAX_RETRIES = 3
_MAX_BACKOFF_SECONDS = 20.0

# One shared connection pool for the process lifetime. No credentials are
# ever stored on it — api_key is passed per-request via headers, so this is
# safe to share across tenants/requests (see server.py's contextvar-based
# credential isolation, which is what actually keeps tenants apart).
_http_client: httpx.AsyncClient | None = None


def _get_http_client() -> httpx.AsyncClient:
    global _http_client
    if _http_client is None:
        _http_client = httpx.AsyncClient(timeout=_TIMEOUT, follow_redirects=True)
    return _http_client


# status_code -> (error code, retryable). status_code 0 means a network/
# connection-level failure (no response at all).
_STATUS_TO_CODE: dict[int, tuple[str, bool]] = {
    0: ("upstream_error", True),
    400: ("invalid_argument", False),
    401: ("unauthorized", False),
    403: ("unauthorized", False),
    404: ("not_found", False),
    422: ("invalid_argument", False),
    408: ("upstream_error", True),
    429: ("rate_limited", True),
}


def _classify(status_code: int) -> tuple[str, bool]:
    if status_code in _STATUS_TO_CODE:
        return _STATUS_TO_CODE[status_code]
    if status_code >= 500:
        return "upstream_error", True
    return "invalid_argument", False


MAYBE_DONE = (
    "The change may have executed: no clear answer came back from Opsgenie. "
    "Check the current state first, do not simply send it again."
)
NOT_DONE_429 = "Not executed: Opsgenie rate-limited the request. Wait a little and send it again."


class OpsgenieError(Exception):
    def __init__(
        self,
        status_code: int,
        message: str,
        *,
        retryable: bool | None = None,
        refused: bool | None = None,
        code: str | None = None,
    ):
        self.status_code = status_code
        self.message = message
        # explicit overrides for changes: a write whose outcome is unknown is not retryable,
        # a 429 write was not carried out and is. `refused` = the vendor said no, nothing changed.
        self.retryable = retryable
        self.refused = refused
        self._code = code  # explicit error code; the generated tools then use to_envelope() as is
        super().__init__(f"Opsgenie API error {status_code}: {message}")

    def to_envelope(self) -> str:
        code, retryable = _classify(self.status_code)
        if self._code:
            code = self._code
        if self.retryable is not None:
            retryable = self.retryable
        env = error_envelope(code, self.message, retryable)
        if self._code and self.status_code:
            d = json.loads(env)
            d["error"]["http_status"] = self.status_code
            env = json.dumps(d, ensure_ascii=False, separators=(",", ":"))
        return env


class OpsgenieClient:
    """Async httpx client wrapping the Opsgenie REST API.

    Auth is a per-tenant API key sent as `Authorization: GenieKey <apiKey>` —
    the same header format Opsgenie's own docs specify. Reuses the
    module-level connection pool (see _get_http_client) across every call
    made through this instance, rather than opening a new connection per
    request.
    """

    def __init__(self, api_key: str, base_url: str):
        self._api_key = api_key
        self._base_url = base_url.rstrip("/")

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"GenieKey {self._api_key}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        }

    def _clean_params(self, params: dict | None) -> dict:
        if not params:
            return {}
        return {k: v for k, v in params.items() if v is not None}

    async def get(self, path: str, params: dict | None = None) -> Any:
        return await self._request("GET", path, params=params)

    async def post(self, path: str, params: dict | None = None, json_body: Any = None) -> Any:
        return await self._request("POST", path, params=params, json_body=json_body)

    async def put(self, path: str, params: dict | None = None, json_body: Any = None) -> Any:
        return await self._request("PUT", path, params=params, json_body=json_body)

    async def patch(self, path: str, params: dict | None = None, json_body: Any = None) -> Any:
        return await self._request("PATCH", path, params=params, json_body=json_body)

    async def delete(self, path: str, params: dict | None = None) -> Any:
        return await self._request("DELETE", path, params=params)

    async def _request(
        self, method: str, path: str, params: dict | None = None, json_body: Any = None
    ) -> Any:
        url = f"{self._base_url}{path}"
        headers = self._headers()
        params = self._clean_params(params)
        if method.upper() != "GET":
            kwargs = {"json": json_body} if json_body is not None else {}
            return await self._send_once(method, url, headers, params, **kwargs)
        client = _get_http_client()

        last_exc: Exception | None = None
        for attempt in range(_MAX_RETRIES + 1):
            try:
                resp = await client.request(
                    method, url, headers=headers, params=params, json=json_body
                )
            except httpx.RequestError as e:
                last_exc = e
                if attempt < _MAX_RETRIES:
                    await asyncio.sleep(min(2**attempt, _MAX_BACKOFF_SECONDS))
                    continue
                raise OpsgenieError(0, f"{e or type(e).__name__} (url={url})") from e

            if resp.status_code in _RETRYABLE_STATUS and attempt < _MAX_RETRIES:
                delay = self._retry_delay(resp, attempt)
                await asyncio.sleep(delay)
                continue

            self._raise_for_status(resp)
            return self._parse_body(resp)

        # Unreachable in practice (loop always returns or raises above), but
        # keeps type checkers happy and guards against future edits.
        if last_exc:
            raise OpsgenieError(0, f"{last_exc}") from last_exc
        raise OpsgenieError(0, "request failed with no response")

    async def request(
        self,
        method: str,
        path: str,
        *,
        params: dict | None = None,
        json_body: Any = None,
        form_body: dict | None = None,
        content: str | None = None,
        content_type: str | None = None,
        multipart_body: dict | None = None,
        headers: dict[str, str] | None = None,
        side_effect: bool = False,
    ) -> Any:
        """Generic call for spec-generated tools. Only GET is retried; changes (incl. GET-typed ones flagged side_effect) are sent once."""
        if not path.startswith("/v"):
            raise ValueError("path must start with /v1 or /v2")
        extra_headers = headers
        headers = self._headers()
        kwargs: dict[str, Any] = {}
        if json_body is not None:
            kwargs["json"] = json_body
        elif form_body is not None:
            headers.pop("Content-Type", None)
            kwargs["data"] = form_body
        elif multipart_body is not None:
            headers.pop("Content-Type", None)
            kwargs["files"] = {
                k: (None, json.dumps(v) if isinstance(v, (dict, list, bool)) else str(v))
                for k, v in multipart_body.items() if k != "file_name"
            }
            if "file" in multipart_body:  # a file part needs a file name
                kwargs["files"]["file"] = (str(multipart_body.get("file_name") or "attachment"), str(multipart_body["file"]))
        elif content is not None:
            headers["Content-Type"] = content_type or "text/plain"
            kwargs["content"] = content.encode()
        if extra_headers:
            headers.update(extra_headers)
        url = f"{self._base_url}{path}"
        if method.upper() != "GET" or side_effect:
            return await self._send_once(method, url, headers, self._clean_params(params), **kwargs)
        attempts = _MAX_RETRIES + 1
        client = _get_http_client()
        for attempt in range(attempts):
            try:
                resp = await client.request(method, url, headers=headers, params=self._clean_params(params), **kwargs)
            except httpx.RequestError as e:
                if attempt < attempts - 1:
                    await asyncio.sleep(min(2**attempt, _MAX_BACKOFF_SECONDS))
                    continue
                raise OpsgenieError(0, f"{e or type(e).__name__} (url={url})") from e
            if resp.status_code in _RETRYABLE_STATUS and attempt < attempts - 1:
                await asyncio.sleep(self._retry_delay(resp, attempt))
                continue
            self._raise_for_status(resp)
            return self._parse_body(resp)

    async def _send_once(self, method: str, url: str, headers: dict, params: dict, **kwargs: Any) -> Any:
        """Send a change exactly once, never following a redirect, and say plainly whether it may have run."""
        client = _get_http_client()
        try:
            resp = await client.request(
                method, url, headers=headers, params=params, follow_redirects=False, **kwargs
            )
        except httpx.RequestError as e:
            raise OpsgenieError(
                0, f"{MAYBE_DONE} ({e or type(e).__name__})", retryable=False, refused=False, code="upstream_error"
            ) from e
        status = resp.status_code
        if status == 429:
            raise OpsgenieError(429, NOT_DONE_429, retryable=True, refused=True)
        if 400 <= status < 500 and status != 408:
            self._raise_for_status(resp)
        if status >= 400 or 300 <= status < 400 or (status != 204 and not resp.content):
            raise OpsgenieError(status, f"{MAYBE_DONE} (HTTP {status})", retryable=False, refused=False, code="upstream_error")
        data = self._parse_body(resp)
        if isinstance(data, dict) and set(data) == {"raw_response"}:  # a 200 that is not JSON confirms nothing
            raise OpsgenieError(status, f"{MAYBE_DONE} (HTTP {status}, not JSON)", retryable=False, refused=False, code="upstream_error")
        return data

    def _retry_delay(self, resp: httpx.Response, attempt: int) -> float:
        retry_after = resp.headers.get("Retry-After")
        if retry_after:
            try:
                return min(float(retry_after), _MAX_BACKOFF_SECONDS)
            except ValueError:
                pass
        return min(2**attempt, _MAX_BACKOFF_SECONDS)

    def _parse_body(self, resp: httpx.Response) -> Any:
        if not resp.content:
            return None
        try:
            return resp.json()
        except ValueError:
            return {"raw_response": resp.text}

    def _raise_for_status(self, resp: httpx.Response) -> None:
        if resp.status_code >= 400:
            try:
                detail = resp.json()
                if isinstance(detail, dict):
                    msg = detail.get("message") or str(detail)
                else:
                    msg = str(detail)
            except ValueError:
                msg = resp.text
            raise OpsgenieError(resp.status_code, str(msg))
