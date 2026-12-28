"""The ``next`` command: when the next new episode of a show is on, and on which channels."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone, tzinfo
from typing import Any, Optional

from . import collect
from .airings import Airing, Episode
from .api import Api, ApiError
from .calendar import calendar
from .collect import Found, NotFound
from .screen import paint, say

PLANS = "https://tvguideapi.com/pricing"


def options(p: argparse.ArgumentParser) -> None:
    p.add_argument("show", nargs="*", help='one show or more, each in quotes. "The Office (2005)" picks one by its year')
    p.add_argument("-c", "--country", default="", metavar="CC", help="the country to watch in, by its two letters, such as GB (the one of your channels)")
    p.add_argument("-d", "--days", dest="ahead", type=int, default=14, metavar="N", help="days ahead, up to 14 (14)")
    p.add_argument("-n", "--episodes", type=int, default=3, metavar="N", help="how many new episodes of each show at most (3)")
    p.add_argument("-r", "--repeats", action="store_true", help="also every showing of an episode that was on before")
    p.add_argument("-z", "--time-zone", metavar="ZONE", help="times in this zone, such as Europe/London (this computer's)")
    p.add_argument("--calendar", metavar="FILE", help="write the new episodes to a calendar file, such as shows.ics")
    p.add_argument("--json", action="store_true", default=argparse.SUPPRESS, help="print everything as JSON, and never ask anything")


def zone(name: Optional[str]) -> Optional[tzinfo]:
    if not name:
        return None
    from zoneinfo import ZoneInfo
    try:
        return ZoneInfo(name)
    except Exception:
        raise NotFound(f"{name} is not a time zone this computer knows. They look like Europe/London.") from None


def check(args: argparse.Namespace, country: str) -> None:
    """Says what is wrong with a question before a key is asked for."""
    if not any(s.strip() for s in args.show):
        raise NotFound('Name a show, such as xmltv-guide next "EastEnders" --country GB')
    if len(country) != 2 or not country.isalpha():
        raise NotFound("Say where you watch with --country and two letters, such as GB, US or TH.")
    if not 1 <= args.ahead <= 14 or args.episodes < 1:
        raise NotFound("--days is from 1 to 14, and --episodes is 1 or more.")
    zone(args.time_zone)


def gather(api: Api, args: argparse.Namespace, country: str, here: Optional[tzinfo], now: datetime) -> list[Found]:
    out: list[Found] = []
    names: Optional[dict[str, str]] = None
    for want in (s.strip() for s in args.show if s.strip()):
        one, others = collect.show(api, want)
        if others:
            say(f"Taking {one.name}. Others by that name: {', '.join(others)}.")
        try:
            if names is None:
                names = collect.channels(api, country)
            collect.sort_out(api, one, collect.coming(api, one.key, country, args.ahead, names, now), country, args.episodes)
        except ApiError as e:
            if e.status not in (402, 403):
                raise
            one.guides = False
        if not one.new and one.status != "Ended":
            one.dated = collect.next_dated(api, one.key, now.astimezone(here).date())
        out.append(one)
    return out


def _when(t: datetime, here: Optional[tzinfo]) -> str:
    t = t.astimezone(here)
    return f"{t:%a} {t.day} {t:%b}, {t:%H:%M}"


def _where(a: Airing) -> str:
    more = f" and {len(a.channels) - 4} more" if len(a.channels) > 4 else ""
    return ", ".join(a.channels[:4]) + more + (f"   later on {', '.join(a.later[:3])}" if a.later else "")


def show_one(d: Found, args: argparse.Namespace, here: Optional[tzinfo], now: datetime) -> None:
    print("\n" + (paint(d.name, "blue") if sys.stdout.isatty() else d.name) + "".join(f"   {p}" for p in (d.network, d.status) if p) + "\n")
    for n, (a, e) in enumerate(d.new):
        print(f"  {'On now' if a.start <= now else 'Next' if not n else 'Then':<7} {_when(a.start, here):<18} {e.label if e and e.label else 'A new episode'}")
        print(f"  {'':<26} {_where(a)}")
    if d.more:
        print(f"  {'':<26} and {d.more} more new after that. Add --episodes {len(d.new) + d.more} to see them.")
    if not d.guides:
        print(f"  The key's plan does not read coming TV guides, so there is no time and no channel. The plans: {PLANS}")
    elif not d.new:
        print(f"  No new episode is in the guides of the next {args.ahead} days." if d.other else f"  It is not in the guides of the next {args.ahead} days.")
    if d.dated and d.dated.first_air:
        day = d.dated.first_air
        print(f"  The next episode with a date is {d.dated.label or 'not named yet'}, on {day:%a} {day.day} {day:%b %Y}" + (f" on {d.network}." if d.network else "."))
    elif not d.new:
        print("  The show has ended." if d.status == "Ended" else "  No coming episode has a date yet.")
    if d.other and args.repeats:
        print("\n  On before, or not said")
        for a in d.other:
            print(f"    {_when(a.start, here):<18} {_where(a)}")
    elif d.other:
        print(f"\n  Also on {len(d.other)} more time{'s' if len(d.other) > 1 else ''} with an episode that is not new, first {_when(d.other[0].start, here)}, {_where(d.other[0])}. Add --repeats to see them.")


def _text(t: datetime) -> str:
    return t.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _airing(a: Airing) -> dict[str, Any]:
    return {"start": _text(a.start), "stop": _text(a.stop), "channels": list(a.channels), "later_on": list(a.later), "episode_id": a.episode}


def _about(e: Optional[Episode]) -> dict[str, Any]:
    return {"season": e.season if e else None, "number": e.number if e else None, "name": e.name if e else None, "first_air": e.first_air.isoformat() if e and e.first_air else None}


def _row(d: Found) -> dict[str, Any]:
    return {"id": d.key, "show": d.name, "network": d.network, "status": d.status, "guides_read": d.guides, "new": [{**_airing(a), **_about(e)} for a, e in d.new], "more_new": d.more,
            "other": [_airing(a) for a in d.other], "next_with_a_date": {"episode_id": d.dated.key, **_about(d.dated)} if d.dated else None}


def run(api: Api, args: argparse.Namespace, country: str) -> None:
    now = datetime.now(timezone.utc)
    here = zone(args.time_zone)
    found = gather(api, args, country, here, now)
    entries = [(d.name, a, e) for d in found for a, e in d.new]
    if args.calendar and entries:
        with open(args.calendar, "w", encoding="utf-8", newline="") as f:
            f.write(calendar(entries))
        say(f"Written: {args.calendar}. Open it with a calendar to add the episodes.")
    elif args.calendar:
        say(f"No new episode, so {args.calendar} was not written.")
    if args.json:
        print(json.dumps({"country": country, "days": args.ahead, "shows": [_row(d) for d in found]}, indent=2, ensure_ascii=False))
        return
    for d in found:
        show_one(d, args, here, now)
    print(f"\nTimes are in {here or now.astimezone().tzinfo}.")
