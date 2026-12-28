"""The xmltv-guide command."""

from __future__ import annotations

import argparse
import getpass
import json
import os
import sys
import threading
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

from . import collect, episodes, guide, home, screen, store
from ._version import __version__
from .api import BASE_URL, Api, ApiError
from .screen import paint, say

FREE_KEY = "https://tvguideapi.com/documentation/free-key"
PLANS = "https://tvguideapi.com/pricing"


class Stop(Exception):
    """Ends the run with a message for the person."""


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="xmltv-guide", description="Make an XMLTV guide file for Kodi, Jellyfin, Emby, Plex and TVheadend.",
                                epilog=f"Needs a TV Guide API key: {FREE_KEY}")
    p.add_argument("--version", action="version", version=f"xmltv-guide {__version__}")
    p.add_argument("-o", "--out", default="guide.xml", metavar="FILE", help="where to write it; a name ending in .gz is compressed (guide.xml)")
    p.add_argument("-d", "--days", type=int, default=int(os.environ.get("DAYS") or 7), metavar="N", help="days ahead, 1 to 14 (7)")
    p.add_argument("--channels", metavar="IDS", help="channel ids for this run only, separated by commas")
    p.add_argument("--json", action="store_true", help="print a summary as JSON when done, and never ask anything")
    what = p.add_subparsers(dest="what", metavar="serve, next, add, list, remove, key")
    add = what.add_parser("add", help="find a channel by name and keep it")
    add.add_argument("name", nargs="+")
    add.add_argument("-c", "--country", help="two letters, such as GB")
    what.add_parser("list", help="the channels kept")
    remove = what.add_parser("remove", help="drop a channel, by name or id")
    remove.add_argument("name", nargs="+")
    what.add_parser("key", help="change the API key")
    keep = what.add_parser("serve", help="keep the guide up to date and give it to every player in the house, with a page to choose channels on")
    keep.add_argument("--port", type=int, default=int(os.environ.get("PORT") or 8077), help="where it listens (8077)")
    keep.add_argument("--host", default=os.environ.get("HOST") or "0.0.0.0", help="127.0.0.1 for this computer only (the whole house)")
    keep.add_argument("--playlist", default=os.environ.get("PLAYLIST", ""), metavar="FILE", help="an M3U playlist, a file or an address: its channels are found by name")
    keep.add_argument("--country", default=os.environ.get("COUNTRY", ""), help="two letters, such as GB, for finding them")
    keep.add_argument("--every", type=float, default=float(os.environ.get("EVERY") or 24), metavar="HOURS", help="hours from one guide to the next (24)")
    episodes.options(what.add_parser("next", help="when the next new episode of a show is on, and on which channels"))
    return p


def ask_key(config: dict[str, Any], quiet: bool) -> tuple[Api, dict[str, Any]]:
    """The key from TVG_KEY, then the saved one, then the person. A new one is checked before it is kept."""
    base = os.environ.get("TVG_BASE_URL", BASE_URL)
    key = os.environ.get("TVG_KEY", "").strip() or config["key"]
    if key:
        api = Api(key, base_url=base)
        return api, api.account()
    if quiet or not sys.stdin.isatty():
        raise Stop(f"No API key. Set TVG_KEY, or run xmltv-guide by hand once. A free key: {FREE_KEY}")
    say(f"A TV Guide API key is needed. Get a free one, with no card: {FREE_KEY}")
    key = getpass.getpass("Paste the key (it stays hidden): ").strip()
    if not key:
        raise Stop("No key given.")
    api = Api(key, base_url=base)
    account = api.account()
    config["key"] = key
    store.save(config)
    say(paint("✓ ", "green") + f"The key works and is kept in {store.path()}")
    return api, account


def add_channels(api: Api, config: dict[str, Any], name: str, country: Optional[str], quiet: bool) -> int:
    found = api.search(name, country or None)
    if not found:
        raise Stop(f"No channel called {name}{' in ' + country if country else ''}. Try a shorter name, or another country with --country.")
    exact = [c for c in found if str(c.get("name", "")).lower() == name.lower()]
    if len(found) == 1 or quiet or not sys.stdin.isatty():
        if len(found) > 1 and len(exact) != 1:
            raise Stop(f"{len(found)} channels match {name}. Give the full name and --country, or run it by hand to pick one:\n  "
                       + "\n  ".join(f"{c['id']}  {screen.channel(c)}" for c in found[:10]))
        picked = exact if len(exact) == 1 else found[:1]
    else:
        picked = [found[i] for i in screen.choose(f"Channels matching {name}", [screen.channel(c) for c in found])]
    have = {c["id"] for c in config["channels"]}
    new = [{k: c.get(k) for k in ("id", "name", "country", "logo")} for c in picked if c["id"] not in have]
    config["channels"] += new
    store.save(config)
    for c in new:
        say(paint("✓ ", "green") + f"Added {c['name']}")
    if picked and not new:
        say("Already on the list.")
    return len(new)


def first_channels(api: Api, config: dict[str, Any]) -> None:
    say("\nWhich channels do you want in the guide?")
    config["country"] = input(f"Country, two letters{' (' + config['country'] + ')' if config['country'] else ', such as GB'}: ").strip().upper() or config["country"]
    while True:
        name = input("Channel name, or enter when you have them all: ").strip()
        if not name:
            break
        try:
            add_channels(api, config, name, config["country"], False)
        except Stop as e:
            say(str(e))


def make(args: argparse.Namespace, config: dict[str, Any]) -> dict[str, Any]:
    if not 1 <= args.days <= 14:
        raise Stop("--days is 1 to 14.")
    api, account = ask_key(config, args.json)
    if args.channels:
        channels = [api.channel(i.strip()) for i in args.channels.split(",") if i.strip()]
    else:
        if not config["channels"] and not args.json and sys.stdin.isatty():
            first_channels(api, config)
        channels = config["channels"]
    if not channels:
        raise Stop('No channels yet. Add one: xmltv-guide add "BBC One" --country GB')
    free = account.get("plan") == "free"
    start, end = guide.window(args.days, free=free)
    if free:
        say(paint("The free key reads yesterday only, ", "blue") + f"so this file is yesterday's guide, to try it out.\nToday and 14 days ahead come with the Live plan: {PLANS}")
    listings = guide.fetch(api, [c["id"] for c in channels], start, end, screen.progress)
    out = Path(args.out).expanduser()
    if not listings:
        raise Stop(f"No listings came back for these channels, so {out} was left as it was.")
    size = guide.write(guide.build(channels, listings), out)
    with_guide = {row["channel"] for row in listings}
    return {"file": str(out.resolve()), "bytes": size, "channels": len(channels), "programmes": len(listings),
            "from": min(r["start"] for r in listings), "to": max(r["stop"] for r in listings),
            "no_listings": [c.get("name") or c["id"] for c in channels if c["id"] not in with_guide],
            "plan": account.get("plan"), "calls": api.calls, "calls_left": api.quota_left}


def show(done: dict[str, Any]) -> None:
    rows = [("File", done["file"]), ("Channels", str(done["channels"])), ("Programmes", f"{done['programmes']:,}"),
            ("From", done["from"][:16].replace("T", " ") + " UTC"), ("To", done["to"][:16].replace("T", " ") + " UTC"),
            ("Calls", f"{done['calls']}" + (f", {done['calls_left']:,} left" if done["calls_left"] is not None else ""))]
    screen.panel("TV guide ready", rows)
    if done["no_listings"]:
        say(f"No listings for: {', '.join(done['no_listings'])}")


def serve(args: argparse.Namespace, config: dict[str, Any]) -> None:
    if not 1 <= args.days <= 14 or args.every < 1:
        raise Stop("--days is 1 to 14, and --every 1 or more.")
    api, _ = ask_key(config, False)
    if args.country:
        config["country"] = args.country.strip().upper()
        store.save(config)
    held = home.Home(api, days=args.days, every=args.every, playlist_at=args.playlist, say=lambda text: say(f"[{datetime.now():%H:%M:%S}] {text}"))
    try:
        web = home.server(held, args.host, args.port)
    except OverflowError:
        raise Stop("--port is a number up to 65535.") from None
    say(f"Open http://localhost:{web.server_address[1]} here, or the address of this computer from anywhere in the house. Ctrl+C ends it.")
    threading.Thread(target=held.run, daemon=True).start()
    try:
        web.serve_forever()
    finally:
        web.server_close()


def run(args: argparse.Namespace) -> None:
    config = store.load()
    if args.what == "serve":
        serve(args, config)
    elif args.what == "key":
        config["key"] = ""
        os.environ.pop("TVG_KEY", None)
        ask_key(config, False)
    elif args.what == "next":
        country = (args.country or config["country"]).strip().upper()
        episodes.check(args, country)
        api, _ = ask_key(config, args.json)
        episodes.run(api, args, country)
    elif args.what == "add":
        api, _ = ask_key(config, args.json)
        add_channels(api, config, " ".join(args.name), (args.country or config["country"]).upper(), args.json)
    elif args.what == "list":
        if args.json:
            print(json.dumps(config["channels"], ensure_ascii=False, indent=2))
        elif not config["channels"]:
            say("No channels yet.")
        for c in [] if args.json else config["channels"]:
            print(f"{c['id']}  {screen.channel(c)}")
    elif args.what == "remove":
        name = " ".join(args.name).lower()
        keep = [c for c in config["channels"] if name not in (c["id"].lower(), str(c.get("name")).lower())]
        if len(keep) == len(config["channels"]):
            raise Stop(f"{' '.join(args.name)} is not on the list.")
        config["channels"] = keep
        store.save(config)
        say(paint("✓ ", "green") + "Removed.")
    else:
        done = make(args, config)
        print(json.dumps(done, ensure_ascii=False, indent=2)) if args.json else show(done)


def main(argv: Optional[list[str]] = None) -> int:
    try:
        run(parser().parse_args(argv))
        return 0
    except (Stop, collect.NotFound) as e:
        say(str(e))
    except ApiError as e:
        if e.status == 401:
            say(paint("The API does not know this key. ", "red") + "Give it another: xmltv-guide key")
        elif e.code == "upgrade_required":
            say(f"{e} {PLANS}")
        else:
            say(paint("Stopped: ", "red") + str(e))
    except OSError as e:
        say(paint("Could not write the file, or listen there: ", "red") + str(e))
    except (KeyboardInterrupt, EOFError):
        say("\nStopped. Nothing was changed.")
    return 1
