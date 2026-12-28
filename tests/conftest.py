from __future__ import annotations

import json
import threading
from datetime import datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import parse_qs, urlsplit

import pytest
from show_api import Shows

CHANNELS = [
    {"id": "ch_one", "name": "Harbour One", "country": "GB", "categories": ["general"], "logo": "https://example.com/one.png", "also_known_as": ["Harbour 1"]},
    {"id": "ch_two", "name": "Harbour Two", "country": "GB", "categories": ["sports"], "logo": None},
    {"id": "ch_off", "name": "Night Channel", "country": "GB", "categories": None, "logo": None},
]


class Server:
    """A small TV Guide API with made-up channels, so the tests need no network and no key."""

    def __init__(self) -> None:
        self.plan = "live"
        self.asked: list[tuple[str, dict[str, str], str]] = []
        self.fail: list[tuple[int, dict[str, Any], dict[str, str]]] = []
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self) -> None:
                u = urlsplit(self.path)
                q = {k: v[0] for k, v in parse_qs(u.query).items()}
                outer.asked.append((u.path, q, self.headers["Authorization"]))
                status, body, headers = outer.fail.pop(0) if outer.fail else (200, {"data": outer.answer(u.path, q), "meta": {}}, {"X-Quota-Remaining": "480"})
                raw = json.dumps(body).encode()
                self.send_response(status)
                for k, v in {**headers, "Content-Length": str(len(raw))}.items():
                    self.send_header(k, v)
                self.end_headers()
                self.wfile.write(raw)

            def log_message(self, *args: Any) -> None:
                pass

        self.http = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.http.server_port}/v1"
        threading.Thread(target=self.http.serve_forever, daemon=True).start()

    def answer(self, path: str, q: dict[str, str]) -> Any:
        if path == "/v1/usage":
            return {"plan": self.plan}
        if path == "/v1/channels/search":
            return [c for c in CHANNELS if q["q"].lower() in c["name"].lower() and q.get("country", "GB") == c["country"]]
        if path == "/v1/guide":
            start, end = (datetime.fromisoformat(q[k].replace("Z", "+00:00")) for k in ("from", "to"))
            rows = []
            for c in q["channels"].split(","):
                t = start - timedelta(hours=1)
                while t < end and c != "ch_off":
                    rows.append({"channel": c, "start": t.strftime("%Y-%m-%dT%H:%M:%SZ"), "stop": (t + timedelta(hours=3)).strftime("%Y-%m-%dT%H:%M:%SZ"), "title": "News & <Weather>"})
                    t += timedelta(hours=3)
            return rows
        return next(c for c in CHANNELS if path == f"/v1/channels/{c['id']}")


@pytest.fixture
def server(monkeypatch, tmp_path):
    s = Server()
    monkeypatch.setenv("TVG_BASE_URL", s.url)
    monkeypatch.setenv("TVG_KEY", "key_test")
    monkeypatch.setenv("XMLTV_GUIDE_CONFIG", str(tmp_path / "config.json"))
    monkeypatch.setattr("xmltv_guide.api.time.sleep", lambda s: None)
    yield s
    s.http.shutdown()


@pytest.fixture
def shows(monkeypatch, tmp_path):
    s = Shows()
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("TVG_BASE_URL", s.url)
    monkeypatch.setenv("TVG_KEY", "key_test")
    monkeypatch.setenv("XMLTV_GUIDE_CONFIG", str(tmp_path / "config.json"))
    monkeypatch.setattr("xmltv_guide.api.time.sleep", lambda s: None)
    yield s
    s.http.shutdown()
    s.http.server_close()
