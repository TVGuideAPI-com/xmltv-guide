"""New episodes as a calendar file, which every phone and calendar program can open."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Iterable, Optional

from .airings import Airing, Episode


def _text(s: str) -> str:
    return s.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\r", "").replace("\n", "\\n")


def _fold(line: str) -> str:
    """No line may be longer than 75 bytes: the rest goes on the next, after a space."""
    out: list[str] = []
    now = ""
    for c in line:
        if len((now + c).encode("utf-8")) > (75 if not out else 74):
            out.append(now)
            now = ""
        now += c
    return "\r\n ".join([*out, now])


def _time(t: datetime) -> str:
    return t.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def calendar(entries: Iterable[tuple[str, Airing, Optional[Episode]]], *, now: Optional[datetime] = None) -> str:
    """One entry for each airing, given with the name of its show."""
    out = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//xmltv-guide//EN", "CALSCALE:GREGORIAN"]
    for show, a, e in entries:
        out += ["BEGIN:VEVENT", f"UID:{a.episode or _time(a.start)}@xmltv-guide", f"DTSTAMP:{_time(now or datetime.now(timezone.utc))}", f"DTSTART:{_time(a.start)}", f"DTEND:{_time(a.stop)}",
                f"SUMMARY:{_text(show)}", f"LOCATION:{_text(', '.join(a.channels[:3]))}", f"DESCRIPTION:{_text(chr(10).join(p for p in (e.label if e else '', *a.channels, *a.later) if p))}", "END:VEVENT"]
    return "\r\n".join(map(_fold, [*out, "END:VCALENDAR"])) + "\r\n"
