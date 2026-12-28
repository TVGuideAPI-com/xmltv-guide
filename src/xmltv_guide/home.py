"""One small server in the house that keeps the guide up to date, so that every player reads it from the same address."""

from __future__ import annotations

import gzip
import ipaddress
import json
import os
import threading
import time
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Callable, Optional
from urllib.parse import parse_qs, urlsplit

from . import guide, match, page, playlist, store
from .api import Api, ApiError

MOST = 100
"""Channels of a playlist that are looked up, so that the first run stays within a small plan."""
AGAIN = 1800
"""Seconds until another try after something went wrong."""


class Home:
    """The guide, how it is made, and what the page and the players are told about it."""

    def __init__(self, api: Api, *, days: int = 7, every: float = 24, playlist_at: str = "", say: Callable[[str], None] = lambda text: None) -> None:
        self.api, self.days, self.every, self.playlist_at, self.say = api, days, every, playlist_at, say
        self.config = store.load()
        self.lock = threading.RLock()
        self.wake = threading.Event()
        self.file = store.path().with_name("guide.xml")
        self.xml = b""
        self.made: Optional[datetime] = None
        self.next = 0.0
        self.busy = False
        self.wrong = ""
        self.plan = ""
        self.lines: list[tuple[str, datetime, datetime, str, str]] = []
        self.list_text = ""
        self._old()

    def _old(self) -> None:
        """The guide of the last run, so that a new start has something to give at once."""
        try:
            data, at = self.file.read_bytes(), self.file.stat().st_mtime
            self._take(ET.fromstring(data), data, datetime.fromtimestamp(at, timezone.utc))
            self.next = at + self.every * 3600
        except (OSError, ET.ParseError):
            pass

    def _take(self, tv: ET.Element, data: bytes, at: datetime) -> None:
        lines = [(str(p.get("channel")), _time(str(p.get("start"))), _time(str(p.get("stop"))), p.findtext("title") or "", p.findtext("sub-title") or "") for p in tv.findall("programme")]
        with self.lock:
            self.xml, self.made, self.lines = data, at, sorted(lines)

    def channels(self) -> list[dict[str, Any]]:
        """Those chosen by hand, and those of the playlist that were matched, each once."""
        with self.lock:
            rows = [*self.config["channels"], *({"id": m["guide"], "name": m.get("called") or m["name"]} for m in self.config["map"].values() if m.get("guide"))]
        return list({c["id"]: c for c in reversed(rows)}.values())[::-1]

    def _match(self) -> None:
        """Reads the playlist, and looks up the channels that are new in it. A match made once holds."""
        text = playlist.read(self.playlist_at)
        yours = playlist.channels(text)[:MOST]
        with self.lock:
            held = dict(self.config["map"])
        for c in yours:
            if c.id not in held:
                found = self.api.search(match.bare(c.name), self.config["country"] or None)
                got = match.pick(c.name, found)
                held[c.id] = {"name": c.name, "guide": got["id"], "called": got.get("name")} if got else {"name": c.name, "guide": None, "maybe": [{k: r.get(k) for k in ("id", "name", "country")} for r in found[:5]]}
        with self.lock:
            # What was chosen on the page in the meantime counts for more.
            self.config["map"] = {c.id: self.config["map"].get(c.id, held[c.id]) for c in yours}
            self.list_text = text
            store.save(self.config)

    def make(self) -> None:
        """Makes the guide once. When something goes wrong, the old one stays."""
        with self.lock:
            self.busy = True
        try:
            if self.playlist_at:
                self._match()
            chosen = self.channels()
            if not chosen:
                # Nothing is wrong: they are chosen on the page, and that wakes this up again.
                self.wrong, self.next = "", time.time() + AGAIN
                return
            self.plan = str(self.api.account().get("plan") or "")
            start, end = guide.window(self.days, free=self.plan == "free")
            listings = guide.fetch(self.api, [c["id"] for c in chosen], start, end)
            if not listings:
                raise ApiError("No listings came back for these channels.")
            tv = guide.build(chosen, listings)
            guide.write(tv, self.file)
            self._take(tv, self.file.read_bytes(), datetime.now(timezone.utc))
            self.wrong, self.next = "", time.time() + self.every * 3600
            self.say(f"Guide made: {len(chosen)} channels, {len(listings):,} programmes, {self.api.calls} calls so far.")
        except (ApiError, OSError, ValueError) as e:
            # An error of the system can hold the address of the playlist, and with it a password.
            self.wrong = str(e) if isinstance(e, ApiError) else f"The playlist or the guide file could not be read or written ({type(e).__name__})."
            self.next = time.time() + AGAIN
            self.say(f"No new guide: {self.wrong} The old one stays.")
        finally:
            with self.lock:
                self.busy = False

    def run(self) -> None:
        """Makes the guide when it is due or asked for, and never ends."""
        while True:
            if not self.wake.wait(max(0.0, min(3600.0, self.next - time.time()))) and time.time() < self.next:
                continue
            self.wake.clear()
            self.make()

    def soon(self) -> None:
        self.wake.set()

    def now(self) -> dict[str, Any]:
        """What is on now and next on each channel, by its name."""
        at = datetime.now(timezone.utc)
        with self.lock:
            lines = self.lines
        found: dict[str, dict[str, Any]] = {}
        for c in self.channels():
            mine = [x for x in lines if x[0] == c["id"] and x[2] > at]
            on = next((x for x in mine if x[1] <= at), None)
            found[str(c.get("name") or c["id"])] = {"id": c["id"], "now": _said(on), "next": _said(next((x for x in mine if x[1] > at), None))}
        return {"made": self.made.isoformat(timespec="seconds") if self.made else None, "channels": found}

    def state(self) -> dict[str, Any]:
        """All the page shows. The key and the address of the playlist are no part of it."""
        on = {x["id"]: x["now"] for x in self.now()["channels"].values()}
        with self.lock:
            return {"channels": [{**c, "now": on.get(c["id"]), "by_hand": any(c["id"] == k["id"] for k in self.config["channels"])} for c in self.channels()], "country": self.config["country"], "plan": self.plan, "days": self.days,
                    "made": self.made.isoformat(timespec="seconds") if self.made else None, "programmes": len(self.lines), "last": max(x[2] for x in self.lines).isoformat() if self.lines else None, "busy": self.busy or self.wake.is_set(), "wrong": self.wrong,
                    "calls_left": self.api.quota_left, "playlist": bool(self.playlist_at), "open": [{"yours": k, "name": m["name"], "maybe": m.get("maybe") or []} for k, m in self.config["map"].items() if m.get("guide") is None]}

    def change(self, what: str, a: dict[str, Any]) -> None:
        """One change from the page, kept at once. The guide is made again a moment later."""
        with self.lock:
            if what == "add" and str(a.get("id", "")).startswith("ch_"):
                if all(c["id"] != a["id"] for c in self.config["channels"]):
                    self.config["channels"].append({"id": str(a["id"]), "name": str(a.get("name") or a["id"]), "country": a.get("country"), "logo": a.get("logo")})
            elif what == "remove":
                self.config["channels"] = [c for c in self.config["channels"] if c["id"] != a.get("id")]
                for m in self.config["map"].values():
                    if m.get("guide") == a.get("id"):
                        m.update(guide=False)
            elif what == "match" and a.get("yours") in self.config["map"]:
                self.config["map"][a["yours"]].update(guide=str(a["guide"]) if a.get("guide") else False, called=a.get("name"))
            elif what != "refresh":
                raise ValueError(what)
            store.save(self.config)
        self.soon()

    def playlist_text(self, at: str) -> str:
        with self.lock:
            to = {k: m["guide"] for k, m in self.config["map"].items() if m.get("guide")}
            return playlist.joined(self.list_text, to.get, f"{at}/guide.xml")


def _time(stamp: str) -> datetime:
    return datetime.strptime(stamp, "%Y%m%d%H%M%S %z")


def _said(x: Optional[tuple[str, datetime, datetime, str, str]]) -> Optional[dict[str, str]]:
    return {"title": x[3], "episode": x[4], "start": x[1].isoformat(), "stop": x[2].isoformat()} if x else None


def at_home(host: str) -> bool:
    """Whether a name is one of the house: an address, a single word, or an ending that routers use. Another website that sends a browser here comes under its own name, and is turned away."""
    name = urlsplit(f"//{host}").hostname or ""
    try:
        ipaddress.ip_address(name)
        return True
    except ValueError:
        more = [h.strip().lower() for h in os.environ.get("HOSTS", "").split(",") if h.strip()]
        return bool(name) and ("." not in name or name.endswith((".local", ".lan", ".home", ".home.arpa", ".internal", ".localdomain")) or name in more)


def server(home: Home, host: str, port: int) -> ThreadingHTTPServer:
    class Handler(BaseHTTPRequestHandler):
        server_version = "xmltv-guide"
        sys_version = ""
        timeout = 30

        def give(self, status: int, body: Any, kind: str = "application/json; charset=utf-8", **more: str) -> None:
            data = body if isinstance(body, bytes) else (body if isinstance(body, str) else json.dumps(body, ensure_ascii=False)).encode("utf-8")
            self.send_response(status)
            for k, v in {"Content-Type": kind, "Content-Length": str(len(data)), "Cache-Control": "no-cache", "X-Content-Type-Options": "nosniff", **more}.items():
                self.send_header(k, v)
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(data)

        def do_GET(self) -> None:
            u = urlsplit(self.path)
            if not at_home(self.headers.get("Host", "")):
                self.give(403, {"error": "Open this by its address in the house, or name it in HOSTS."})
            elif u.path == "/":
                self.give(200, page.HTML, "text/html; charset=utf-8", **{"X-Frame-Options": "DENY"})
            elif u.path in ("/guide.xml", "/guide.xml.gz"):
                if not home.xml:
                    self.give(503, "The guide is not made yet. Look again in a minute.", "text/plain; charset=utf-8", **{"Retry-After": "60"})
                elif u.path.endswith(".gz"):
                    self.give(200, gzip.compress(home.xml, mtime=0), "application/gzip")
                else:
                    self.give(200, home.xml, "application/xml; charset=utf-8")
            elif u.path == "/playlist.m3u" and home.playlist_at:
                self.give(200, home.playlist_text(f"http://{self.headers['Host']}"), "audio/x-mpegurl; charset=utf-8")
            elif u.path == "/now.json":
                self.give(200, home.now())
            elif u.path == "/api/state":
                self.give(200, home.state())
            elif u.path == "/api/search":
                q = {k: v[0].strip() for k, v in parse_qs(u.query).items()}
                try:
                    found = home.api.search(q["q"], (q.get("country") or "").upper() or None) if len(q.get("q", "")) > 1 else []
                    self.give(200, [{k: c.get(k) for k in ("id", "name", "country", "logo")} for c in found])
                except ApiError as e:
                    self.give(502, {"error": str(e)})
            else:
                self.give(404, {"error": "There is nothing here."})

        do_HEAD = do_GET

        def do_POST(self) -> None:
            u = urlsplit(self.path)
            size = self.headers.get("Content-Length", "")
            # A page of another website cannot send this kind of content here without being asked first, and it is never let through.
            if not at_home(self.headers.get("Host", "")) or self.headers.get("Content-Type") != "application/json" or not size.isdigit() or int(size) > 10_000:
                self.give(403, {"error": "Not from here."})
                return
            try:
                a = json.loads(self.rfile.read(int(size)))
                if not u.path.startswith("/api/") or not isinstance(a, dict):
                    raise ValueError(u.path)
                home.change(u.path[5:], a)
                self.give(200, home.state())
            except (ValueError, KeyError):
                self.give(400, {"error": "That could not be understood."})

        def log_message(self, *args: Any) -> None:
            pass

    return ThreadingHTTPServer((host, port), Handler)
