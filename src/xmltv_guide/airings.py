"""Tells new episodes from repeats in a list of coming showings. Plain sums, with no API."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from typing import Iterable, Optional

TOGETHER = timedelta(minutes=12)
"""Showings that begin this close to each other are one airing: guides of the same channel often differ by some minutes."""
LATE = re.compile(r"(?:\+|\bplus\s?)([1-9])\b", re.I)
"""A channel that shows everything some hours later, such as Channel Six +1."""
AMERICAS = frozenset("AG AR AW BB BM BO BR BS BZ CA CL CO CR CU CW DM DO EC GD GF GP GT GY HN HT JM KN KY LC MQ MX NI PA PE PR PY SR SV TC TT US UY VC VE VG VI".split())


@dataclass(frozen=True)
class Showing:
    episode: Optional[str]
    """The id of the episode. None when the guide does not say which one it is."""
    channel: str
    start: datetime
    stop: datetime
    new: bool = False
    """Whether the guide calls it new."""


@dataclass(frozen=True)
class Episode:
    key: str
    name: Optional[str] = None
    season: Optional[int] = None
    number: Optional[int] = None
    first_air: Optional[date] = None
    """The day it went out for the first time, where the show comes from."""

    @property
    def label(self) -> str:
        """Such as S41 E157, Episode 7012."""
        count = f"S{self.season} E{self.number}" if self.season is not None and self.number is not None else ""
        return ", ".join(p for p in (count, self.name or "") if p)


@dataclass(frozen=True)
class Airing:
    """An episode going out once, on one channel or on several together."""

    episode: Optional[str]
    start: datetime
    stop: datetime
    channels: tuple[str, ...]
    later: tuple[str, ...]
    """Channels that show everything an hour or more later."""
    new: bool


def airings(showings: Iterable[Showing]) -> list[Airing]:
    """The showings, with those that belong together made into one, the soonest first."""
    of: dict[Optional[str], list[Showing]] = {}
    for s in showings:
        of.setdefault(s.episode, []).append(s)
    out: list[Airing] = []
    for key, his in of.items():
        his.sort(key=lambda s: (s.start, s.channel))
        late = {id(s) for s in his if _is_late(s, his)}
        groups: list[list[Showing]] = []
        for s in his:
            if id(s) in late:
                continue
            if groups and s.start - groups[-1][0].start <= TOGETHER:
                groups[-1].append(s)
            else:
                groups.append([s])
        for g in groups:
            copies = [s.channel for s in his if id(s) in late and abs(s.start - _delay(s) - g[0].start) <= TOGETHER]
            out.append(Airing(key, g[0].start, g[0].stop, tuple(dict.fromkeys(s.channel for s in g)), tuple(dict.fromkeys(copies)), any(s.new for s in g)))
    return sorted(out, key=lambda a: (a.start, a.channels))


def _delay(s: Showing) -> timedelta:
    found = LATE.search(s.channel)
    return timedelta(hours=int(found[1])) if found else timedelta()


def _is_late(s: Showing, others: list[Showing]) -> bool:
    delay = _delay(s)
    return bool(delay) and any(not _delay(o) and abs(o.start - (s.start - delay)) <= TOGETHER for o in others)


def first_shown(start: datetime, episode: Episode, country: str) -> bool:
    """Whether a showing is on the day the episode goes out for the first time, or before it.

    That day is the one where the show comes from, and the time is UTC: an evening in the Americas is the next day by then."""
    if not episode.first_air:
        return False
    here = start.astimezone(timezone.utc) - timedelta(hours=10 if country in AMERICAS else 0)
    return episode.first_air >= here.date()
