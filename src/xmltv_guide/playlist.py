"""The channels of an M3U playlist, and the same playlist with the guide's own channel ids in it."""

from __future__ import annotations

import re
import urllib.request
from pathlib import Path
from typing import Callable, NamedTuple, Optional

_PART = re.compile(r'([\w-]+)="([^"]*)"')


class Channel(NamedTuple):
    id: str
    """The ``tvg-id``, or the name where there is none."""
    name: str


def _read_line(line: str) -> Optional[Channel]:
    """The channel of one line, or None for radio, films and lines without a name."""
    if not line.upper().startswith("#EXTINF:"):
        return None
    parts = {k.lower(): v.strip() for k, v in _PART.findall(line)}
    # The name comes after the first comma that is not inside a quoted part.
    name = _PART.sub("", line).partition(",")[2].strip() or parts.get("tvg-name", "")
    length = re.match(r"#EXTINF:\s*(-?\d+)", line, re.I)
    if not name or parts.get("radio", "").lower() in ("true", "1") or (length and int(length[1]) > 0):
        return None
    return Channel(parts.get("tvg-id") or name, name)


def _lines(text: str) -> list[str]:
    return text.lstrip("\ufeff").splitlines()


def channels(text: str) -> list[Channel]:
    """Every TV channel once."""
    out: dict[str, Channel] = {}
    for line in _lines(text):
        c = _read_line(line.strip())
        if c:
            out.setdefault(c.id, c)
    return list(out.values())


def joined(text: str, guide_id: Callable[[str], Optional[str]], guide: str) -> str:
    """The playlist with the address of the guide on its first line and, for each channel that has one, the guide's id. All else stays as it is."""
    out = [f'#EXTM3U x-tvg-url="{guide}" url-tvg="{guide}"']
    for line in _lines(text):
        if line.strip().upper().startswith("#EXTM3U"):
            continue
        c = _read_line(line.strip())
        to = guide_id(c.id) if c else None
        if to:
            line = re.sub(r'\s*\btvg-id="[^"]*"', "", line.strip())
            line = re.sub(r"(?i)^(#EXTINF:\s*-?\d+)", lambda m: f'{m[1]} tvg-id="{to}"', line, count=1)
        out.append(line)
    return "\n".join(out) + "\n"


def read(where: str) -> str:
    """From a file, or from an address."""
    if re.match(r"https?://", where, re.I):
        # The address often holds a password, so it is never printed.
        with urllib.request.urlopen(urllib.request.Request(where, headers={"User-Agent": "Mozilla/5.0"}), timeout=60) as answer:
            data: bytes = answer.read(50_000_000)
            return data.decode("utf-8", "replace")
    return Path(where).expanduser().read_text(encoding="utf-8", errors="replace")
