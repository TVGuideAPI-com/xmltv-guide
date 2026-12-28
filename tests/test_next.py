from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from xmltv_guide import cli, store

GB = ("--country", "gb", "--time-zone", "UTC")


def run(capsys: pytest.CaptureFixture[str], *args: str) -> tuple[int, str, str]:
    code = cli.main(["next", *args])
    got = capsys.readouterr()
    return code, got.out, got.err


def test_the_next_episodes(shows: Any, capsys: pytest.CaptureFixture[str]) -> None:
    code, out, err = run(capsys, "harbour", *GB)
    assert code == 0 and not err, err
    lines = [x.strip() for x in out.splitlines() if x.strip()]
    # The one that was on yesterday is not next, though the guide has it first.
    assert lines[1].startswith("Next") and "S3 E10, The Storm" in lines[1] and lines[2] == "Six, Six HD   later on Six +1"
    assert lines[3].startswith("Then") and "S3 E11, The Storm" in lines[3] and "Also on 3 more times" in out and "None" not in out
    # Every episode is looked up once, and the list of episodes is not needed.
    asked = [p for p, _ in shows.asked]
    assert sorted(p for p in asked if "/episodes/" in p) == ["/v1/episodes/ep_10", "/v1/episodes/ep_11", "/v1/episodes/ep_9"] and not any(p.endswith("/episodes") for p in asked)


def test_repeats_and_json(shows: Any, capsys: pytest.CaptureFixture[str]) -> None:
    out = run(capsys, "Harbour", *GB, "--repeats", "-n", "1")[1]
    assert "Then" not in out and out.split("On before")[1].count("Seven") == 3
    d = json.loads(run(capsys, "Harbour", *GB, "--json")[1])["shows"][0]
    assert [n["number"] for n in d["new"]] == [10, 11] and d["new"][0]["later_on"] == ["Six +1"] and d["next_with_a_date"] is None and d["status"] == "Running"


def test_only_as_many_as_asked_for(shows: Any, capsys: pytest.CaptureFixture[str]) -> None:
    out = run(capsys, "Quarry", *GB, "-n", "1")[1]
    assert "S3 E3" in out and "Then" not in out and "and 2 more new after that. Add --episodes 3" in out and "Also on 1 more time" in out


def test_nothing_new_in_the_guides(shows: Any, capsys: pytest.CaptureFixture[str]) -> None:
    out = run(capsys, "Lighthouse", *GB)[1]
    assert "It is not in the guides of the next 14 days." in out and "The next episode with a date is S3 E10" in out
    code, out, err = run(capsys, "The Office", *GB)
    assert code == 0 and "The show has ended." in out and "Taking The Office (2001). Others by that name: The Office (2005)." in err
    out = run(capsys, "The Office (2005)", *GB)[1]
    assert "No new episode is in the guides" in out and "No coming episode has a date yet." in out and "Also on 1 more time" in out


def test_a_key_that_reads_no_guides(shows: Any, capsys: pytest.CaptureFixture[str]) -> None:
    shows.no_guides = True
    code, out, _ = run(capsys, "Harbour", *GB)
    assert code == 0 and "does not read coming TV guides" in out and "The next episode with a date is S3 E10" in out


def test_a_calendar(shows: Any, capsys: pytest.CaptureFixture[str]) -> None:
    code, _, err = run(capsys, "Harbour", "Lighthouse", *GB, "--calendar", "shows.ics")
    assert code == 0 and "Written: shows.ics" in err and Path("shows.ics").read_bytes().count(b"BEGIN:VEVENT") == 2
    assert "was not written" in run(capsys, "Lighthouse", *GB, "--calendar", "none.ics")[2] and not Path("none.ics").exists()


def test_mistakes_are_said_plainly(shows: Any, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch) -> None:
    for args, said in ((["--country", "GB"], "Name a show"), (["x", "--country", "England"], "two letters"), (["x", *GB, "--days", "15"], "1 to 14"), (["x", *GB, "-n", "0"], "1 or more"), (["x", "--country", "GB", "-z", "Mars"], "not a time zone")):
        code, out, err = run(capsys, *args)
        assert code == 1 and not out and said in err and not shows.asked, err
    for name in ("Nobody", "Harbour (1980)"):
        code, _, err = run(capsys, name, *GB)
        assert code == 1 and f"No show is called {name}" in err
    monkeypatch.setenv("TVG_KEY", "")
    assert "No API key" in run(capsys, "x", "--country", "GB", "--json")[2]


def test_the_country_of_the_channels_is_enough(shows: Any, capsys: pytest.CaptureFixture[str]) -> None:
    store.save({**store.load(), "country": "GB"})
    code, out, err = run(capsys, "Harbour", "-z", "UTC")
    assert code == 0 and "Six, Six HD" in out, err
    # The choice of the whole command works before and after its name.
    assert cli.main(["--json", "next", "Harbour"]) == 0 and json.loads(capsys.readouterr().out)["country"] == "GB"
