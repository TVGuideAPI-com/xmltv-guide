from __future__ import annotations

import gzip
import stat
import sys
import xml.etree.ElementTree as ET
from datetime import datetime, timezone

import pytest

from xmltv_guide import guide

FULL = {
    "channel": "ch_one", "start": "2026-10-07T19:00:00Z", "stop": "2026-10-07T20:30:00+01:00", "title": "Harbour \x0bStories", "sub_title": None,
    "description": "Two boats & one storm.", "category": ["drama", "soap"], "image": "https://example.com/a.jpg?a=1&b=2",
    "title_local": {"text": "เรื่องเล่า", "lang": "th"}, "description_local": None, "episode_num": "8.8.", "lang": "en", "rating": "PG",
    "flags": {"new": True, "premiere": True, "repeat": False, "last_chance": False}, "show": {"genres": ["Drama", "Family"]},
    "episode": {"season": 41, "number": 7, "name": "The First Crossing", "orig_air": "2026-10-07"}, "film": None,
}


def programme(**change):
    return guide.build([], [{**FULL, **change}]).find("programme")


def test_a_programme_carries_everything_a_media_server_reads():
    p = programme()
    assert dict(p.attrib) == {"start": "20261007190000 +0000", "stop": "20261007193000 +0000", "channel": "ch_one"}
    assert [(t.text, t.get("lang")) for t in p.findall("title")] == [("Harbour Stories", "en"), ("เรื่องเล่า", "th")]
    assert p.findtext("sub-title") == "The First Crossing" and p.findtext("date") == "20261007"
    assert [c.text for c in p.findall("category")] == ["Drama", "Soap", "Family"]
    assert {e.get("system"): e.text for e in p.findall("episode-num")} == {"onscreen": "S41E07", "xmltv_ns": "40.6."}
    assert p.find("new") is not None and p.find("premiere") is not None and p.find("previously-shown") is None
    assert p.findtext("rating/value") == "PG"


def test_the_order_is_the_one_the_format_asks_for():
    order = ["title", "sub-title", "desc", "date", "category", "icon", "episode-num", "previously-shown", "premiere", "last-chance", "new", "rating"]
    p = programme(flags={"new": True, "premiere": True, "repeat": True, "last_chance": True})
    places = [order.index(e.tag) for e in p]
    assert places == sorted(places) and set(e.tag for e in p) == set(order)


def test_a_bare_listing_is_enough():
    p = guide.build([], [{"channel": "c", "start": "2026-10-07T19:00:00Z", "stop": "2026-10-07T20:00:00Z", "title": "News"}]).find("programme")
    assert [e.tag for e in p] == ["title"]


def test_episode_numbers():
    assert programme(episode=None).findtext("episode-num") == "8.8."
    assert programme(episode=None, episode_num="Episode nine").find("episode-num") is None
    special = programme(episode={"season": 0, "number": 3})
    assert [e.text for e in special.findall("episode-num")] == ["S00E03"]


def test_channels_have_every_name_once():
    tv = guide.build([{"id": "c", "name": "One", "also_known_as": ["One", "1"], "logo": "https://example.com/1.png"}, {"id": "d"}], [])
    first, second = tv.findall("channel")
    assert [n.text for n in first.findall("display-name")] == ["One", "1"] and first.find("icon").get("src").endswith("1.png")
    assert second.get("id") == "d"


def test_the_window():
    now = datetime(2026, 12, 24, 22, 10, tzinfo=timezone.utc)
    assert [t.day for t in guide.window(3, free=False, now=now)] == [24, 27]
    assert [t.day for t in guide.window(3, free=True, now=now)] == [23, 24]


def test_calls_cover_the_window_once():
    start, end = guide.window(7, free=False, now=datetime(2026, 12, 1, tzinfo=timezone.utc))
    asks = list(guide.calls([str(i) for i in range(45)], start, end))
    assert len(asks) == 9 and max(len(c) for c, _, _ in asks) == 20
    assert asks[0][1] == start and asks[-1][2] == end


@pytest.mark.parametrize("name", ["guide.xml", "deep/folder/guide.xml.gz"])
def test_the_file_is_whole_readable_and_replaces_the_old_one(tmp_path, name):
    out = tmp_path / name
    for _ in range(2):
        guide.write(guide.build([{"id": "c", "name": "ช่อง 3"}], [FULL]), out)
    raw = out.read_bytes()
    text = gzip.decompress(raw) if name.endswith(".gz") else raw
    assert text.startswith(b'<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE tv')
    assert ET.fromstring(text).findtext("channel/display-name") == "ช่อง 3"
    assert [p.name for p in out.parent.iterdir()] == [out.name]
    if sys.platform != "win32":
        assert stat.S_IMODE(out.stat().st_mode) == 0o644
