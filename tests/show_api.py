"""A made-up part of the TV Guide API: shows, their coming showings and their episodes."""

from __future__ import annotations

import json
import threading
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import parse_qs, urlsplit

NOW = datetime.now(timezone.utc).replace(second=0, microsecond=0)


def text(t: datetime) -> str:
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def aired(hours: float, channel: str, episode: str | None, new: bool = False, country: str = "GB") -> dict[str, Any]:
    start = NOW + timedelta(hours=hours)
    return {"channel": channel, "country": country, "start": text(start), "stop": text(start + timedelta(minutes=30)), "listing": f"ls_{channel}_{hours}", "episode_id": episode, "title": "x", "new": new}


def of(key: str, name: str, premiered: str | None, status: str = "Running") -> dict[str, Any]:
    return {"id": key, "name": name, "type": "Scripted", "status": status, "premiered": premiered, "network": {"id": "nw_1", "name": "Six", "country": "GB", "kind": "network"}}


CHANNELS = [{"id": "ch_6", "name": "Six"}, {"id": "ch_6h", "name": "Six HD"}, {"id": "ch_61", "name": "Six +1"}, {"id": "ch_7", "name": "Seven"}]
SHOWS = [of("sh_w", "Harbour Watch", None), of("sh_h", "Harbour", "2015-02-01"), of("sh_o", "The Office", "2001-07-09", "Ended"), of("sh_p", "The Office", "2005-03-24"), of("sh_q", "Quarry", "2020-01-01"), of("sh_l", "Lighthouse", "2020-01-01")]
AIRINGS = {
    # Yesterday's episode again, then two new ones: the guide calls the first new, and the second only has its date.
    "sh_h": [aired(-2, "ch_6", "ep_9", True), aired(2, "ch_7", "ep_9"), aired(5, "ch_6", "ep_10", True), aired(5, "ch_6h", "ep_10"), aired(6, "ch_61", "ep_10"), aired(5, "ch_us", "ep_10", True, "US"), aired(30, "ch_7", "ep_10"), aired(53, "ch_6", "ep_11"), aired(60, "ch_7", None)],
    # One that was on without a word, and is called new later on, and many new ones.
    "sh_q": [aired(1, "ch_7", "ep_3"), aired(9, "ch_6", "ep_3", True), aired(33, "ch_6", "ep_10", True), aired(57, "ch_6", "ep_11", True)],
    "sh_p": [aired(-0.2, "ch_7", "ep_3")],
}
DAYS = {"ep_3": -900, "ep_9": -1, "ep_10": 0, "ep_11": 3, "ep_12": 40, "ep_13": 47}


def episode(key: str) -> dict[str, Any]:
    return {"show_id": "sh", "episode_id": key, "season": 3, "number": int(key[3:]), "name": "The Storm", "type": "regular", "orig_air": (NOW + timedelta(days=DAYS[key])).date().isoformat(), "runtime": 30, "summary": None}


class Shows:
    """A small TV Guide API with made-up shows, so the tests need no network and no key."""

    def __init__(self) -> None:
        self.asked: list[tuple[str, dict[str, str]]] = []
        self.no_guides = False
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self) -> None:
                u = urlsplit(self.path)
                q = {k: v[0] for k, v in parse_qs(u.query).items()}
                outer.asked.append((u.path, q))
                status, body = outer.answer(u.path.split("/")[2:], q)
                raw = json.dumps(body).encode()
                self.send_response(status)
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

            def log_message(self, *args: Any) -> None:
                pass

        self.http = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.http.server_port}/v1"
        threading.Thread(target=self.http.serve_forever, args=(0.01,), daemon=True).start()

    def answer(self, parts: list[str], q: dict[str, str]) -> tuple[int, dict[str, Any]]:
        rows: list[dict[str, Any]]
        if parts[0] == "usage":
            return 200, {"data": {"plan": "live"}}
        if parts[0] == "episodes":
            return 200, {"data": episode(parts[1])}
        if parts[-1] == "airings":
            if self.no_guides:
                return 402, {"error": {"code": "upgrade_required", "message": "Not on this plan."}}
            return 200, {"data": AIRINGS.get(parts[1], []), "meta": {"count": 1}}
        if parts[-1] == "search":
            rows = [r for r in SHOWS if q["q"].casefold() in str(r["name"]).casefold()]
        elif parts[-1] == "episodes":
            rows = [episode(k) for k in DAYS] if parts[1] in ("sh_h", "sh_l") else [episode("ep_3")]
        else:
            rows = CHANNELS
        n = int(q.get("cursor", "0"))
        return 200, {"data": rows[n:n + 3], "meta": {"next_cursor": str(n + 3) if n + 3 < len(rows) else None}} if parts[-1] != "search" else {"data": rows, "meta": {}}
