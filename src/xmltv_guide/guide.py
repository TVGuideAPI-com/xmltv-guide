"""Listings in, XMLTV out."""

from __future__ import annotations

import gzip
import os
import re
import tempfile
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable, Iterable, Iterator, Optional

from ._version import __version__
from .api import Api

DAYS_A_CALL = 3
CHANNELS_A_CALL = 20
# Characters XML does not allow, which would make the whole file unreadable.
_NOT_XML = re.compile("[^\t\n\r\u0020-\ud7ff\ue000-\ufffd\U00010000-\U0010ffff]")


def window(days: int, *, free: bool, now: Optional[datetime] = None) -> tuple[datetime, datetime]:
    """The time to ask for: yesterday on a free key, otherwise from midnight today, so what is on now is there too."""
    midnight = (now or datetime.now(timezone.utc)).astimezone(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    return (midnight - timedelta(days=1), midnight) if free else (midnight, midnight + timedelta(days=days))


def calls(channels: list[str], start: datetime, end: datetime) -> Iterator[tuple[list[str], datetime, datetime]]:
    """Each call the window needs, small enough to answer quickly."""
    at = start
    while at < end:
        until = min(end, at + timedelta(days=DAYS_A_CALL))
        for i in range(0, len(channels), CHANNELS_A_CALL):
            yield channels[i:i + CHANNELS_A_CALL], at, until
        at = until


def fetch(api: Api, channels: list[str], start: datetime, end: datetime,
          tell: Callable[[int, int], None] = lambda done, of: None) -> list[dict[str, Any]]:
    """Every listing of the window, once each, in order."""
    asks = list(calls(channels, start, end))
    found: dict[tuple[str, str], dict[str, Any]] = {}
    for n, (some, a, b) in enumerate(asks):
        tell(n, len(asks))
        for row in api.guide(some, _iso(a), _iso(b)):
            # A programme over midnight comes with both days.
            if row.get("start") and row.get("stop") and row.get("title"):
                found[(str(row["channel"]), str(row["start"]))] = row
    tell(len(asks), len(asks))
    return [found[k] for k in sorted(found)]


def build(channels: Iterable[dict[str, Any]], listings: Iterable[dict[str, Any]]) -> ET.Element:
    """The XMLTV document. Elements come in the order the XMLTV format asks for."""
    tv = ET.Element("tv", {"generator-info-name": f"xmltv-guide {__version__}", "generator-info-url": "https://tvguideapi.com"})
    for c in channels:
        el = ET.SubElement(tv, "channel", {"id": str(c["id"])})
        for name in dict.fromkeys(n for n in [c.get("name"), *(c.get("also_known_as") or [])] if n):
            _text(el, "display-name", name)
        if c.get("logo"):
            ET.SubElement(el, "icon", {"src": _clean(c["logo"])})
    for row in listings:
        _programme(tv, row)
    return tv


def _programme(tv: ET.Element, row: dict[str, Any]) -> None:
    el = ET.SubElement(tv, "programme", {"start": _stamp(row["start"]), "stop": _stamp(row["stop"]), "channel": str(row["channel"])})
    lang, flags = row.get("lang"), row.get("flags") or {}
    episode, film, show = row.get("episode") or {}, row.get("film") or {}, row.get("show") or {}
    _text(el, "title", row["title"], lang)
    _local(el, "title", row.get("title_local"))
    _text(el, "sub-title", row.get("sub_title") or episode.get("name"), lang)
    _text(el, "desc", row.get("description"), lang)
    _local(el, "desc", row.get("description_local"))
    _text(el, "date", str(episode.get("orig_air") or film.get("year") or row.get("year") or "").replace("-", ""))
    categories = [str(c) for c in [*(row.get("category") or []), *(show.get("genres") or [])]]
    for name in dict.fromkeys(c[:1].upper() + c[1:].lower() for c in categories):
        _text(el, "category", name, "en")
    if row.get("image"):
        ET.SubElement(el, "icon", {"src": _clean(row["image"])})
    season, number = episode.get("season"), episode.get("number")
    if isinstance(season, int) and isinstance(number, int):
        _text(el, "episode-num", f"S{season:02d}E{number:02d}", system="onscreen")
        # xmltv_ns counts from nought.
        if season > 0 and number > 0:
            _text(el, "episode-num", f"{season - 1}.{number - 1}.", system="xmltv_ns")
    elif re.fullmatch(r"[\d/ ]*\.[\d/ ]*\.[\d/ ]*", str(row.get("episode_num") or "-")):
        _text(el, "episode-num", row["episode_num"], system="xmltv_ns")
    if flags.get("repeat"):
        ET.SubElement(el, "previously-shown")
    if flags.get("premiere"):
        ET.SubElement(el, "premiere")
    if flags.get("last_chance"):
        ET.SubElement(el, "last-chance")
    if flags.get("new"):
        ET.SubElement(el, "new")
    if isinstance(row.get("rating"), str):
        _text(ET.SubElement(el, "rating"), "value", row["rating"])


def _text(parent: ET.Element, tag: str, value: Any, lang: Any = None, system: Optional[str] = None) -> None:
    text = _clean(value or "").strip()
    if text:
        ET.SubElement(parent, tag, {**({"lang": str(lang)} if lang else {}), **({"system": system} if system else {})}).text = text


def _local(parent: ET.Element, tag: str, value: Any) -> None:
    if isinstance(value, dict):
        _text(parent, tag, value.get("text"), value.get("lang"))


def _clean(value: Any) -> str:
    return _NOT_XML.sub("", str(value))


def _iso(t: datetime) -> str:
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def _stamp(iso: str) -> str:
    """``2026-10-07T19:00:00Z`` as XMLTV writes it. Always UTC, so summer time cannot shift it."""
    t = datetime.fromisoformat(iso.replace("Z", "+00:00"))
    return (t if t.tzinfo else t.replace(tzinfo=timezone.utc)).astimezone(timezone.utc).strftime("%Y%m%d%H%M%S +0000")


def write(tv: ET.Element, path: Path) -> int:
    """Writes the file whole or not at all, so a media server never reads half of one. Ends in ``.gz``: compressed."""
    if hasattr(ET, "indent"):
        ET.indent(tv, " ")
    text = b'<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE tv SYSTEM "xmltv.dtd">\n' + ET.tostring(tv, encoding="utf-8") + b"\n"
    data = gzip.compress(text, mtime=0) if path.suffix == ".gz" else text
    path.parent.mkdir(parents=True, exist_ok=True)
    handle, temp = tempfile.mkstemp(dir=path.parent, prefix=".xmltv-")
    try:
        with os.fdopen(handle, "wb") as f:
            f.write(data)
        # Other programs, running as other users, have to be able to read it.
        os.chmod(temp, 0o644)
        os.replace(temp, path)
    except BaseException:
        os.unlink(temp)
        raise
    return len(data)
