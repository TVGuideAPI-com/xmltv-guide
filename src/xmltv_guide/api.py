"""The few calls this tool makes to the TV Guide API, with the standard library only."""

from __future__ import annotations

import http.client
import json
import platform
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Iterator, Optional

from ._version import __version__

BASE_URL = "https://api.tvguideapi.com/v1"


class ApiError(Exception):
    """The API said no, or could not be reached. ``code`` is its own word for why, and never changes."""

    def __init__(self, message: str, *, status: int = 0, code: str = "no_answer", plan: Optional[str] = None) -> None:
        super().__init__(message)
        self.status = status
        self.code = code
        self.plan = plan


class Api:
    def __init__(self, key: str, *, base_url: str = BASE_URL, timeout: float = 60.0, retries: int = 3) -> None:
        self._key = key
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.retries = retries
        self.calls = 0
        self.quota_left: Optional[int] = None

    def __repr__(self) -> str:
        return f"<Api {self.base_url}>"

    def get(self, path: str, **params: Any) -> Any:
        """The ``data`` of one answer."""
        return self.answer(path, **params)["data"]

    def rows(self, path: str, *, most: int = 10, **params: Any) -> Iterator[dict[str, Any]]:
        """Every row of a list, page after page, and no more than ``most`` pages."""
        cursor: Optional[str] = None
        for _ in range(most):
            body = self.answer(path, cursor=cursor, **params)
            data, meta = body["data"], body.get("meta")
            yield from (r for r in data if isinstance(r, dict)) if isinstance(data, list) else ()
            following = meta.get("next_cursor") if isinstance(meta, dict) else None
            if not following or following == cursor:
                return
            cursor = str(following)

    def answer(self, path: str, **params: Any) -> dict[str, Any]:
        """One whole answer. Waits out the minute's limit, and tries again after a lost connection."""
        query = urllib.parse.urlencode({k: v for k, v in params.items() if v is not None})
        request = urllib.request.Request(f"{self.base_url}{path}" + (f"?{query}" if query else ""), headers={
            "Authorization": f"Bearer {self._key}",
            "Accept": "application/json",
            "User-Agent": f"xmltv-guide/{__version__} python/{platform.python_version()}",
        })
        for attempt in range(self.retries + 1):
            last = attempt == self.retries
            try:
                with urllib.request.urlopen(request, timeout=self.timeout) as answer:
                    self.calls += 1
                    left = answer.headers.get("X-Quota-Remaining", "")
                    self.quota_left = int(left) if left.isdigit() else self.quota_left
                    body = json.loads(answer.read().decode("utf-8"))
                if not isinstance(body, dict) or "data" not in body:
                    raise ApiError("The API sent an answer this tool could not read.", code="bad_answer")
                return body
            except urllib.error.HTTPError as e:
                error = _read_error(e)
                wait = e.headers.get("Retry-After", "")
                # The day's or month's calls are used: waiting a minute would not help.
                again = error.status >= 500 or (error.status == 429 and error.code != "quota_exceeded")
                if last or not again:
                    raise error from None
                time.sleep(min(60.0, float(wait) if wait.isdigit() else 2.0 ** attempt))
            except (OSError, http.client.HTTPException, ValueError) as e:
                if last:
                    raise ApiError(f"The TV Guide API could not be reached: {e}") from None
                time.sleep(2.0 ** attempt)
        raise AssertionError("unreachable")

    def account(self) -> dict[str, Any]:
        """The plan, what is left today, and the earliest day the key reads."""
        data = self.get("/usage", days=1)
        return data if isinstance(data, dict) else {}

    def search(self, name: str, country: Optional[str] = None, limit: int = 20) -> list[dict[str, Any]]:
        return list(self.get("/channels/search", q=name, country=country, limit=limit))

    def channel(self, channel_id: str) -> dict[str, Any]:
        return dict(self.get(f"/channels/{urllib.parse.quote(channel_id, safe='')}"))

    def guide(self, channels: list[str], start: str, end: str) -> list[dict[str, Any]]:
        return list(self.get("/guide", channels=",".join(channels), **{"from": start, "to": end}))


def _read_error(e: urllib.error.HTTPError) -> ApiError:
    try:
        error = json.loads(e.read().decode("utf-8"))["error"]
        return ApiError(str(error["message"]), status=e.code, code=str(error["code"]), plan=error.get("plan"))
    except (ValueError, KeyError, TypeError, OSError, http.client.HTTPException):
        return ApiError(f"The TV Guide API answered HTTP {e.code}.", status=e.code, code=f"http_{e.code}")
