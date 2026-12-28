"""Shows, their coming showings and their episodes from the TV Guide API."""

from __future__ import annotations

import re
import unicodedata
import urllib.parse
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from typing import Any, Optional

from .airings import Airing, Episode, Showing, airings, first_shown
from .api import Api, ApiError

LOOKS = 12
"""How many episodes that the guide does not call new are looked up, to see whether they are."""


class NotFound(Exception):
    """No such show, said in words for the person."""


@dataclass
class Found:
    """What is known of one show."""

    key: str
    name: str
    network: Optional[str] = None
    status: Optional[str] = None
    new: list[tuple[Airing, Optional[Episode]]] = field(default_factory=list)
    """The coming new episodes, the soonest first."""
    more: int = 0
    """New episodes after those."""
    other: list[Airing] = field(default_factory=list)
    """Coming showings of episodes that were on before, or that the guide says nothing about."""
    dated: Optional[Episode] = None
    """With no new episode in the guides: the next one that has a date."""
    guides: bool = True
    """False when the plan of the key does not read coming guides."""


def plain(name: str) -> str:
    """A name without accents, capitals, spaces and hyphens."""
    return "".join(c for c in unicodedata.normalize("NFKD", name) if c.isalnum()).casefold()


def _moment(text: Any) -> Optional[datetime]:
    try:
        t = datetime.fromisoformat(str(text).replace("Z", "+00:00"))
    except ValueError:
        return None
    return t if t.tzinfo else t.replace(tzinfo=timezone.utc)


def _year(r: dict[str, Any]) -> str:
    return str(r.get("premiered") or "no year")[:7 if not r.get("premiered") else 4]


def show(api: Api, name: str) -> tuple[Found, list[str]]:
    """A show by its name, or by its name and year as in ``Harbour (2015)``, and the others it could have been."""
    given = re.fullmatch(r"(.+?)\s*\((\d{4})\)", name)
    title, year = (given[1], given[2]) if given else (name, None)
    rows = [r for r in api.rows("/shows/search", most=1, q=title, limit=50) if r.get("id")]
    if year:
        rows = [r for r in rows if _year(r) == year]
    if not rows:
        raise NotFound(f"No show is called {name}.")
    # The API puts the closest first. One with exactly that name comes before the rest.
    rows.sort(key=lambda r: plain(title) != plain(str(r.get("name"))))
    one, same = rows[0], [r for r in rows[1:] if plain(str(r.get("name"))) == plain(title)]
    exact = plain(str(one.get("name"))) == plain(title)
    network = one.get("network") if isinstance(one.get("network"), dict) else None
    others = [] if exact and (year or not same) else [f"{r.get('name')} ({_year(r)})" for r in (same if exact else rows[1:])[:5]]
    return Found(str(one["id"]), f"{one.get('name')}" + (f" ({_year(one)})" if others and one.get("premiered") else ""), str(network["name"]) if network and network.get("name") else None, one.get("status")), others


def channels(api: Api, country: str) -> dict[str, str]:
    """The name of every channel of a country."""
    return {str(r.get("id")): str(r.get("name")) for r in api.rows(f"/countries/{_q(country)}/channels", most=20, limit=500)}


def coming(api: Api, key: str, country: str, days: int, names: dict[str, str], now: datetime) -> list[Showing]:
    """Every showing in the guides that has not ended."""
    found = {}
    for r in api.rows(f"/shows/{_q(key)}/airings", most=50, country=country, days=days):
        start, stop = _moment(r.get("start")), _moment(r.get("stop"))
        if start and stop and stop > now and r.get("country") in (country, None):
            channel = str(r.get("channel"))
            found[channel, start] = Showing(r.get("episode_id") or None, names.get(channel, channel), start, stop, r.get("new") is True)
    return list(found.values())


def episode(api: Api, key: str) -> Optional[Episode]:
    try:
        r = api.get(f"/episodes/{_q(key)}")
    except ApiError as e:
        if e.status == 404:
            return None
        raise
    return _episode(r) if isinstance(r, dict) else None


def _episode(r: dict[str, Any]) -> Episode:
    try:
        day = date.fromisoformat(str(r.get("orig_air"))[:10])
    except ValueError:
        day = None
    return Episode(str(r.get("episode_id")), r.get("name") or None, r.get("season"), r.get("number"), day)


def sort_out(api: Api, one: Found, showings: list[Showing], country: str, want: int) -> None:
    """Puts the coming showings of a show into new episodes and the rest, and looks up as few episodes as it can."""
    known: dict[str, Optional[Episode]] = {}
    new: set[str] = set()
    looks = 0
    for a in airings(showings):
        is_new, full = a.new and a.episode not in new, len(one.new) >= want
        about = None
        if a.episode and a.episode not in new and not full and (is_new or a.episode in known or looks < LOOKS):
            again = a.episode in known
            if not again:
                looks += not is_new
                known[a.episode] = episode(api, a.episode)
            about = known[a.episode]
            is_new = is_new or bool(not again and about and first_shown(a.start, about, country))
        if is_new and a.episode:
            new.add(a.episode)
        if not is_new:
            one.other.append(a)
        elif full:
            one.more += 1
        else:
            one.new.append((a, about))


def next_dated(api: Api, key: str, today: date) -> Optional[Episode]:
    """The first episode in the show's own list with a date from today on."""
    ahead = [e for e in (_episode(r) for r in api.rows(f"/shows/{_q(key)}/episodes", most=40, limit=500)) if e.first_air and e.first_air >= today]
    return min(ahead, key=lambda e: (e.first_air or today, e.season or 0, e.number or 0), default=None)


def _q(text: Any) -> str:
    return urllib.parse.quote(str(text), safe="")
