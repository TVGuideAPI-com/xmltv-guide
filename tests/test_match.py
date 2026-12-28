from __future__ import annotations

import pytest

from xmltv_guide import match, playlist

M3U = '''\ufeff#EXTM3U url-tvg="https://example.com/x.xml"
#EXTINF:-1 tvg-id="harbour1.uk" tvg-name="UK: Harbour One FHD" tvg-logo="https://example.com/a,b.png" group-title="UK, Main",UK: Harbour One FHD
http://example.com/1
#EXTINF:-1 tvg-id="" group-title="Sport",Harbour Two [1080p]
http://example.com/2
#EXTINF:-1 tvg-id="harbour1.uk",Harbour One again
#EXTINF:-1 radio="true",Harbour Radio
#EXTINF:5400 tvg-name="A Film",A Film
#EXTINF:-1 tvg-name="Only In The Part" group-title="Sport",
not a line of it
'''


def test_a_playlist() -> None:
    assert playlist.channels(M3U) == [("harbour1.uk", "UK: Harbour One FHD"), ("Harbour Two [1080p]", "Harbour Two [1080p]"), ("Only In The Part", "Only In The Part")]


@pytest.mark.parametrize("name, plain", [
    ("UK: BBC One FHD", "BBC One"), ("|DE| Das Erste HEVC", "Das Erste"), ("[FR] TF1 (1080p)", "TF1"), ("USA | CNN HD", "CNN"), ("NL - NPO 1 4K", "NPO 1"), ("ITV1 +1 HD", "ITV1 +1"),
    ("E! HD", "E!"), ("HD", "HD"), ("5 USA", "5 USA"), ("BBC: One", "BBC: One"), ("TV 2", "TV 2"),
])
def test_the_name_without_what_playlists_put_round_it(name: str, plain: str) -> None:
    assert match.bare(name) == plain


def test_only_the_same_name_is_a_match() -> None:
    rows = [{"id": "a", "name": "ITV1 +1"}, {"id": "b", "name": "ITV1 London"}, {"id": "c", "name": "ITV 1", "also_known_as": ["ITV"]}, {"id": "d", "name": "ITV1"}]
    picked = {n: (match.pick(n, rows) or {}).get("id") for n in ("UK: ITV1 HD", "ITV1+1", "itv", "ITV2", "ITV1 London FHD")}
    assert picked == {"UK: ITV1 HD": "d", "ITV1+1": "a", "itv": "c", "ITV2": None, "ITV1 London FHD": "b"}
    assert match.key("Télé Été & Co") == match.key("tele ete and co")
