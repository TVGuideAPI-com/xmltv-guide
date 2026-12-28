"""Which channel of the guide a channel of yours is, by its name."""

from __future__ import annotations

import re
import unicodedata
from typing import Any, Optional

# What playlists put round a name: the country before it, and the picture behind it.
_LAND = r"(?:[A-Z]{2}|USA|GER|FRA|ESP|ITA|POR|NED|SWE|NOR|DEN|FIN|POL|TUR)"
_BEFORE = re.compile(rf"^\s*(?:[|\[(]\s*{_LAND}\s*[|\])]|{_LAND}\s*[:|]|{_LAND}\s+[-▎✦]\s)\s*")
_PICTURE = re.compile(r"\b(?:hd|fhd|uhd|sd|hq|4k|8k|hevc|h\.?26[45]|\d{3,4}[pi]|50\s?fps|60\s?fps)\b", re.I)
_ASIDE = re.compile(r"\([^)]*\)|\[[^\]]*\]")


def bare(name: str) -> str:
    """The name without the country before it and what it says of the picture. ``UK: BBC One FHD`` is ``BBC One``."""
    text = _PICTURE.sub(" ", _ASIDE.sub(" ", _BEFORE.sub("", name)))
    return re.sub(r"\s+", " ", text).strip(" -|") or name.strip()


def key(name: str) -> str:
    """What two spellings of one name share. A plus stays, since ``ITV1 +1`` is another channel."""
    text = "".join(c for c in unicodedata.normalize("NFKD", bare(name)) if not unicodedata.combining(c)).casefold()
    return "".join(c for c in text.replace("&", "and") if c.isalnum() or c == "+")


def names(row: dict[str, Any]) -> list[str]:
    return [str(n) for n in [row.get("name"), *(row.get("also_known_as") or [])] if n]


def pick(name: str, found: list[dict[str, Any]]) -> Optional[dict[str, Any]]:
    """The one that has this name, or None when no name is the same. Never a guess: a wrong guide is worse than none."""
    same = [r for r in found if key(name) in map(key, names(r))]
    if not same:
        return None
    # The same letters first, then its own name before another name it goes by, then the order of the search.
    return min(same, key=lambda r: (str(r.get("name", "")).casefold() != name.strip().casefold(), str(r.get("name", "")).casefold() != bare(name).casefold(), key(str(r.get("name", ""))) != key(name)))
