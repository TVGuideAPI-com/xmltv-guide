from __future__ import annotations

import json
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import Any, Iterator

import pytest

from xmltv_guide.api import Api, ApiError


@pytest.fixture
def broken(monkeypatch: pytest.MonkeyPatch) -> Iterator[Any]:
    """A server that breaks off its first answers half way: ``broken.left`` says how many."""
    monkeypatch.setattr(time, "sleep", lambda seconds: None)

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            raw = json.dumps({"data": [1, 2, 3], "meta": {}}).encode()
            self.send_response(200)
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw[:9] if server.left > 0 else raw)
            server.left -= 1

        def log_message(self, *args: Any) -> None:
            pass

    class Server(HTTPServer):
        left = 1

    server = Server(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield server
    server.shutdown()
    server.server_close()


def test_an_answer_that_breaks_off_is_asked_for_again(broken: Any) -> None:
    got = Api("key", base_url=f"http://127.0.0.1:{broken.server_port}").get("/any")
    assert (got["data"] if isinstance(got, dict) else got) == [1, 2, 3]


def test_one_that_always_breaks_off_is_an_api_error(broken: Any) -> None:
    broken.left = 99
    with pytest.raises(ApiError, match="could not be reached"):
        Api("key", base_url=f"http://127.0.0.1:{broken.server_port}").get("/any")
