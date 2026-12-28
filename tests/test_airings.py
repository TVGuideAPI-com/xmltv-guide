from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

from xmltv_guide.airings import Airing, Episode, Showing, airings, first_shown
from xmltv_guide.calendar import calendar

BEGIN = datetime(2026, 12, 1, tzinfo=timezone.utc)


def on(episode: str | None, hours: float, channel: str = "Six", new: bool = False) -> Showing:
    start = BEGIN + timedelta(hours=hours)
    return Showing(episode, channel, start, start + timedelta(minutes=30), new)


def test_channels_together_are_one_airing() -> None:
    got = airings([on("a", 26, "Seven"), on("a", 20, new=True), on("a", 20.1, "Six HD"), on("a", 21, "Six +1")])
    assert [(a.channels, a.later, a.new) for a in got] == [(("Six", "Six HD"), ("Six +1",), True), (("Seven",), (), False)]


def test_a_late_channel_alone_is_an_airing() -> None:
    assert airings([on("a", 21, "Six +1")])[0].channels == ("Six +1",) and airings([]) == []
    # Two different episodes in a row are no copy of each other.
    assert len(airings([on("a", 20), on("b", 21, "Six +1")])) == 2


def test_the_first_day() -> None:
    def new(first: date | None, *when: int, country: str = "GB") -> bool:
        return first_shown(datetime(2026, 12, *when, tzinfo=timezone.utc), Episode("a", first_air=first), country)
    second = date(2026, 12, 2)
    assert new(second, 2, 19) and new(second, 1, 21) and not new(second, 3, 1) and not new(None, 2, 19)
    # Nine in the evening in New York is two at night in UTC, and that afternoon's repeat is not new.
    assert new(second, 3, 2, country="US") and not new(second, 3, 19, country="US")


def test_a_label() -> None:
    assert Episode("a", "The Storm", 3, 12).label == "S3 E12, The Storm" and Episode("a", None, 3, 12).label == "S3 E12" and Episode("a", "The Storm", 3).label == "The Storm" and Episode("a").label == ""


def test_a_calendar() -> None:
    a = Airing("ep_1", BEGIN, BEGIN + timedelta(minutes=30), ("Six", "Six HD"), ("Six +1",), True)
    got = calendar([("Harbour, the long story of a town by the sea and é", a, Episode("ep_1", "The Storm; part 2", 3, 12))], now=BEGIN)
    assert got.endswith("END:VCALENDAR\r\n") and all(len(line.encode()) <= 75 for line in got.split("\r\n"))
    whole = got.replace("\r\n ", "")
    assert "SUMMARY:Harbour\\, the" in whole and "DTEND:20261201T003000Z" in whole and "DESCRIPTION:S3 E12\\, The Storm\\; part 2\\nSix\\nSix HD\\nSix +1" in whole
