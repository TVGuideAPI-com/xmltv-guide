from __future__ import annotations

import gzip
import json
import threading
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET

import pytest

from xmltv_guide import cli, home, playlist, store
from xmltv_guide.api import Api

M3U = """#EXTM3U url-tvg="https://example.com/old.xml"
#EXTINF:-1 tvg-id="h1" tvg-logo="https://example.com/a,b.png" group-title="UK, Main",UK: Harbour One FHD
http://example.com/secret/1
#EXTINF:-1 group-title="Sport",Harbour
http://example.com/secret/2
#EXTINF:-1 radio="true",Harbour Radio
http://example.com/secret/3
"""


class Web:
    def __init__(self, held):
        self.home = held
        self.http = home.server(held, "127.0.0.1", 0)
        self.at = f"http://127.0.0.1:{self.http.server_port}"
        threading.Thread(target=self.http.serve_forever, args=(0.01,), daemon=True).start()

    def get(self, path, body=None, **headers):
        data = None if body is None else json.dumps(body).encode()
        headers = {k.replace("_", "-"): v for k, v in ({"Content_Type": "application/json", **headers} if data else headers).items()}
        try:
            with urllib.request.urlopen(urllib.request.Request(self.at + path, data=data, headers=headers), timeout=20) as got:
                return got.status, got.read(), got.headers
        except urllib.error.HTTPError as e:
            return e.code, e.read(), e.headers

    def json(self, path, body=None):
        status, raw, _ = self.get(path, body)
        assert status == 200, raw
        return json.loads(raw)


@pytest.fixture
def web(server):
    made = []

    def start(**more):
        made.append(Web(home.Home(Api("key_test", base_url=server.url), days=2, **more)))
        return made[-1]

    yield start
    for w in made:
        w.http.shutdown()
        w.http.server_close()


def test_from_an_empty_start_to_every_player(web):
    w = web()
    w.home.make()
    assert w.get("/guide.xml")[0] == 503 and w.json("/api/state")["wrong"] == ""
    found = w.json("/api/search?q=harbour&country=gb")
    assert [c["name"] for c in found] == ["Harbour One", "Harbour Two"] and w.json("/api/search?q=h") == []
    d = w.json("/api/add", found[0])
    assert d["busy"] and [c["name"] for c in d["channels"]] == ["Harbour One"] and w.home.wake.is_set()
    w.json("/api/add", found[0])
    w.home.wake.clear()
    w.home.make()
    status, raw, headers = w.get("/guide.xml")
    tv = ET.fromstring(raw)
    assert status == 200 and headers["Content-Type"].startswith("application/xml") and [c.get("id") for c in tv.findall("channel")] == ["ch_one"]
    assert gzip.decompress(w.get("/guide.xml.gz")[1]) == raw
    now = w.json("/now.json")["channels"]["Harbour One"]
    assert now["now"]["title"] == "News & <Weather>" and now["now"]["stop"] == now["next"]["start"]
    d = w.json("/api/state")
    assert d["programmes"] == len(tv.findall("programme")) and d["channels"][0]["now"] == now["now"] and (d["plan"], d["calls_left"], d["busy"]) == ("live", 480, False)
    page = w.get("/")[1].decode()
    assert "key_test" not in page + json.dumps(d) and "Connect a player" in page
    assert w.json("/api/remove", {"id": "ch_one"})["channels"] == [] and store.load()["channels"] == []


def test_a_playlist_is_matched_once_and_given_back_with_the_guide_in_it(web, server, tmp_path):
    (tmp_path / "tv.m3u").write_text(M3U)
    w = web(playlist_at=str(tmp_path / "tv.m3u"))
    w.home.make()
    d = w.json("/api/state")
    assert [c["id"] for c in d["channels"]] == ["ch_one"] and not d["channels"][0]["by_hand"]
    # Two go by a name like it, and neither is taken for it.
    assert d["open"][0]["name"] == "Harbour" and [m["name"] for m in d["open"][0]["maybe"]] == ["Harbour One", "Harbour Two"]
    assert "secret" not in json.dumps(d)
    w.json("/api/match", {"yours": "Harbour", "guide": "ch_two", "name": "Harbour Two"})
    searched = sum(p.endswith("/search") for p, _, _ in server.asked)
    w.home.make()
    assert sum(p.endswith("/search") for p, _, _ in server.asked) == searched and w.json("/api/state")["open"] == []
    text = w.get("/playlist.m3u")[1].decode()
    assert text.splitlines()[0] == f'#EXTM3U x-tvg-url="{w.at}/guide.xml" url-tvg="{w.at}/guide.xml"' and "old.xml" not in text
    assert '#EXTINF:-1 tvg-id="ch_one" tvg-logo="https://example.com/a,b.png" group-title="UK, Main",UK: Harbour One FHD' in text and '#EXTINF:-1 tvg-id="ch_two" group-title="Sport",Harbour' in text
    assert text.count("http://example.com/secret/") == 3 and '#EXTINF:-1 radio="true",Harbour Radio' in text
    # Taken out on the page, it stays out although the playlist has it.
    w.json("/api/remove", {"id": "ch_one"})
    w.home.make()
    assert [c["id"] for c in w.json("/api/state")["channels"]] == ["ch_two"]


def test_the_old_guide_stays_when_something_goes_wrong(web, server, tmp_path):
    w = web()
    w.json("/api/add", {"id": "ch_two", "name": "Harbour Two"})
    w.home.make()
    old = w.get("/guide.xml")[1]
    server.fail = [(401, {"error": {"code": "unauthorized", "message": "No such key."}}, {})]
    w.home.make()
    assert w.json("/api/state")["wrong"] == "No such key." and w.get("/guide.xml")[1] == old and w.home.next - time.time() < 1801
    # A new start gives the last guide at once, and does not make another before it is due.
    again = web()
    assert again.get("/guide.xml")[1] == old and again.home.next > time.time() + 80_000
    # The address of a playlist can hold a password, so no error repeats it.
    again.home.playlist_at = str(tmp_path / "secret" / "tv.m3u")
    again.home.make()
    assert "secret" not in again.json("/api/state")["wrong"] and "FileNotFoundError" in again.home.wrong


def test_it_wakes_up_when_asked(web):
    w = web()
    threading.Thread(target=w.home.run, daemon=True).start()
    w.json("/api/add", {"id": "ch_one", "name": "Harbour One"})
    until = time.time() + 10
    while not w.home.xml and time.time() < until:
        time.sleep(0.02)
    assert w.home.xml


def test_only_from_the_house(web, monkeypatch):
    for name in ("192.168.1.20:8077", "[::1]:8077", "tv:8077", "nas.local", "tv.home.arpa", "localhost"):
        assert home.at_home(name), name
    for name in ("evil.example", "192.168.1.20.evil.example", "", "local.evil.example:8077"):
        assert not home.at_home(name), name
    monkeypatch.setenv("HOSTS", "tv.example.com, other.example")
    assert home.at_home("tv.example.com:443")
    w = web()
    add = {"id": "ch_one", "name": "x"}
    assert w.get("/guide.xml", Host="evil.example")[0] == 403 and w.get("/api/add", add, Host="evil.example")[0] == 403 and w.get("/api/add", add, Content_Type="text/plain")[0] == 403
    assert w.get("/api/key", {})[0] == 400 and w.get("/api/add", [])[0] == 400 and w.get("/playlist.m3u")[0] == 404 and w.get("/config.json")[0] == 404 and store.load()["channels"] == []


def test_what_is_in_a_playlist():
    assert [c.name for c in playlist.channels(M3U)] == ["UK: Harbour One FHD", "Harbour"]
    assert playlist.joined("#EXTINF:-1 TVG-ID='x',A\r\nhttp://a\r\n", lambda i: None, "g").splitlines()[1:] == ["#EXTINF:-1 TVG-ID='x',A", "http://a"]


def test_serve_says_what_is_wrong(server, capsys):
    assert cli.main(["--days", "20", "serve"]) == 1 and "1 to 14" in capsys.readouterr().err
    assert cli.main(["serve", "--port", "99999"]) == 1 and "65535" in capsys.readouterr().err
