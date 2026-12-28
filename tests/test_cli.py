from __future__ import annotations

import json
import os
import stat
import xml.etree.ElementTree as ET

from xmltv_guide import cli, screen, store

DOWN = {"error": {"code": "server_error", "message": "Down.", "plan": None, "docs": ""}}


def test_add_then_make(server, tmp_path, capsys):
    out = tmp_path / "guide.xml"
    assert cli.main(["add", "harbour", "one", "-c", "gb"]) == 0
    assert cli.main(["add", "Night", "Channel", "-c", "GB"]) == 0
    assert cli.main(["-o", str(out), "-d", "2", "--json"]) == 0
    done = json.loads(capsys.readouterr().out)
    assert (done["channels"], done["no_listings"], done["calls_left"]) == (2, ["Night Channel"], 480)
    tv = ET.parse(out).getroot()
    assert [c.get("id") for c in tv.findall("channel")] == ["ch_one", "ch_off"]
    starts = [p.get("start") for p in tv.findall("programme")]
    assert len(starts) == len(set(starts)) == done["programmes"] and starts == sorted(starts)
    assert tv.find("programme").findtext("title") == "News & <Weather>"
    assert {a for _, _, a in server.asked} == {"Bearer key_test"}


def test_a_free_key_asks_for_yesterday_only(server, tmp_path, capsys):
    server.plan = "free"
    assert cli.main(["-o", str(tmp_path / "g.xml"), "--channels", "ch_one, ch_two", "--days", "14"]) == 0
    asks = [q for p, q, _ in server.asked if p == "/v1/guide"]
    assert len(asks) == 1 and asks[0]["channels"] == "ch_one,ch_two" and asks[0]["from"] < asks[0]["to"]
    assert "yesterday" in capsys.readouterr().err


def test_nothing_found_leaves_the_old_file(server, tmp_path, capsys):
    out = tmp_path / "g.xml"
    out.write_text("old")
    assert cli.main(["-o", str(out), "--channels", "ch_off"]) == 1
    assert out.read_text() == "old" and "left as it was" in capsys.readouterr().err


def test_many_matches_are_listed_when_nobody_can_pick(server, capsys):
    assert cli.main(["--json", "add", "harbour"]) == 1
    said = capsys.readouterr().err
    assert "ch_one" in said and "ch_two" in said and store.load()["channels"] == []
    assert cli.main(["add", "no such channel"]) == 1


def test_adding_twice_listing_and_removing(server, capsys):
    cli.main(["add", "Harbour One"])
    cli.main(["add", "Harbour One"])
    assert len(store.load()["channels"]) == 1
    assert cli.main(["list"]) == 0 and "Harbour One" in capsys.readouterr().out
    assert cli.main(["remove", "harbour", "one"]) == 0 and store.load()["channels"] == []
    assert cli.main(["remove", "ch_one"]) == 1


def test_waits_out_the_minute_and_a_fault_but_not_a_used_up_quota(server, tmp_path, capsys):
    busy = {"error": {"code": "rate_limited", "message": "Slow down."}}
    server.fail = [(429, busy, {"Retry-After": "1"}), (500, DOWN, {})]
    assert cli.main(["-o", str(tmp_path / "g.xml"), "--channels", "ch_one"]) == 0
    server.fail = [(429, {"error": {"code": "quota_exceeded", "message": "No calls left today."}}, {"Retry-After": "9999"})]
    before = len(server.asked)
    assert cli.main(["--channels", "ch_one"]) == 1
    assert len(server.asked) == before + 1 and "No calls left today." in capsys.readouterr().err


def test_a_wrong_key_and_a_missing_one_say_what_to_do(server, monkeypatch, capsys):
    server.fail = [(401, {"error": {"code": "unauthorized", "message": "No."}}, {})]
    assert cli.main(["--channels", "ch_one"]) == 1 and "xmltv-guide key" in capsys.readouterr().err
    monkeypatch.delenv("TVG_KEY")
    assert cli.main(["--json"]) == 1 and "TVG_KEY" in capsys.readouterr().err


def test_an_answer_that_is_not_json(server, monkeypatch, capsys):
    server.fail = [(503, {"nothing": 1}, {})] * 4
    assert cli.main(["--channels", "ch_one"]) == 1 and "HTTP 503" in capsys.readouterr().err


def test_days_are_checked(server, capsys):
    assert cli.main(["--days", "15"]) == 1 and "1 to 14" in capsys.readouterr().err


def test_the_key_file_is_private_and_a_broken_one_is_ignored(server):
    store.save({"key": "k", "country": "GB", "channels": []})
    if os.name != "nt":
        assert stat.S_IMODE(store.path().stat().st_mode) == 0o600
    store.path().write_text("not json")
    assert store.load() == {"key": "", "country": "", "channels": [], "map": {}}


def pick(*keys):
    left = list(keys)
    return screen.choose("Pick", [f"line {i}" for i in range(20)], key=lambda: left.pop(0))


def test_picking_with_the_arrow_keys():
    assert pick("enter") == [0]
    assert pick("down", "space", "down", "down", "space", "enter") == [1, 3]
    assert pick("up", "enter") == [19]
    assert pick("space", "space", "down", "enter") == [1]
    assert pick("space", "quit") == []


def test_the_panel_has_straight_edges(capsys):
    for title in ("Ready", "A title longer than anything under it"):
        screen.panel(title, [("File", "guide.xml"), ("Programmes", "2,418")])
        assert len({len(line) for line in capsys.readouterr().err.splitlines()}) == 1
