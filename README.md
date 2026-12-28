# XMLTV guide: a TV guide for Kodi, Jellyfin, Plex and Home Assistant

An XMLTV guide (EPG) for the TV channels you choose, up to 14 days ahead. Write it to a file with one command, or run a small server at home that keeps it fresh and gives Kodi, Jellyfin, Emby, Plex, TVheadend, Home Assistant and IPTV players one address. The listings come from the [TV Guide API](https://tvguideapi.com), so there are no web pages to break: channels in 189 countries, with episodes, pictures and descriptions. It also tells you when the next new episode of a show is on.

[TV Guide API](https://tvguideapi.com) · [Get a free key](https://tvguideapi.com/documentation/free-key) · [Plans](https://tvguideapi.com/pricing) · [Documentation](https://tvguideapi.com/documentation) · [Support](https://tvguideapi.com/support)

```bash
xmltv-guide add "BBC One" --country GB
xmltv-guide --out guide.xml --days 7     # one file
xmltv-guide serve                        # or one address for the whole house
xmltv-guide next "EastEnders" -c GB      # when is the next new episode on?
```

> **What a free key does.** A free key reads yesterday's listings, so with one this tool makes yesterday's guide. That is enough to see that it loads in your player. Today and the next 14 days come with the [Live plan](https://tvguideapi.com/pricing), with the same command.

## Contents

- [Install](#install)
- [Your first guide](#your-first-guide)
- [One address for the whole house](#one-address-for-the-whole-house): [Docker](#docker) · [Connect a player](#connect-a-player) · [Your playlist](#your-playlist) · [Home Assistant](#home-assistant)
- [Use the file in your player](#use-the-file-in-your-player): [Jellyfin and Emby](#jellyfin-and-emby) · [Kodi](#kodi) · [TVheadend](#tvheadend) · [Plex](#plex)
- [Keep it up to date](#keep-it-up-to-date)
- [When is the next episode on?](#when-is-the-next-episode-on)
- [Every option](#every-option)
- [What is in the file](#what-is-in-the-file)
- [Endpoints it uses](#endpoints-it-uses)
- [Questions](#questions)

## Install

```bash
pip install tvguideapi-xmltv-guide
```

Python 3.9 or newer, on Linux, macOS or Windows. It needs no other packages, so it runs on a small home server.

## Your first guide

Run it with nothing after it:

```bash
xmltv-guide
```

The first time, it asks for your [API key](https://tvguideapi.com/documentation/free-key), your country and the channels you want. You type part of a name and pick with the arrow keys. It remembers all of that, so the next run only writes the file:

```
╭─ TV guide ready ──────────────────╮
│ File        /srv/tv/guide.xml     │
│ Channels    12                    │
│ Programmes  2,418                 │
│ From        2026-12-24 00:00 UTC  │
│ To          2026-12-31 00:00 UTC  │
│ Calls       4, 299,996 left       │
╰───────────────────────────────────╯
```

## One address for the whole house

```bash
xmltv-guide serve
```

This keeps running and makes the guide again every day. Open `http://localhost:8077` on the same computer, or its address from anywhere at home, such as `http://192.168.1.20:8077`. On that page you search for channels, add and remove them, see what is on now and copy the address for each player.

| Address | What it gives |
|---|---|
| `/` | The page where you choose channels |
| `/guide.xml` and `/guide.xml.gz` | The guide, for any player that reads XMLTV |
| `/playlist.m3u` | Your own playlist with the guide linked to it, when you gave it one |
| `/now.json` | What is on now and next on each channel |

If something goes wrong, the last guide stays in place, the page says what happened, and it tries again after half an hour.

### Docker

Save [compose.yaml](compose.yaml) on the server, set your country in it, and start it with your [API key](https://tvguideapi.com/documentation/free-key):

```bash
TVG_KEY=... docker compose up -d
```

The channels and the last guide are kept in the `tv-guide` volume.

### Connect a player

Use the address of your own server in place of `192.168.1.20`. The steps are on the page too, with your address filled in.

| Player | Where the address goes |
|---|---|
| Kodi | PVR IPTV Simple Client, Configure, EPG, Remote path: `http://192.168.1.20:8077/guide.xml` |
| Jellyfin | Dashboard, Live TV, add a TV guide data provider, XMLTV: the same address |
| Emby | Live TV, TV guide data, add XMLTV: the same address |
| Plex | While setting up the DVR, choose an XMLTV guide: the same address |
| TVheadend 4.3 | Configuration, Channel / EPG, EPG Grabber Modules, the XMLTV URL grabber: the same address |

### Your playlist

Give it an M3U playlist, as a file or an address, and it finds the channels by name:

```bash
xmltv-guide serve --playlist playlist.m3u --country GB
```

`UK: BBC One FHD` is found as BBC One. Only the same name counts as a match. The rest are listed on the page, where you pick the right channel or leave it out. Each name is looked up once, and the first 100 channels of the playlist are used.

Then give your player `http://192.168.1.20:8077/playlist.m3u` in place of your own playlist. The streams are the same, and every matched channel carries its guide.

That address gives your stream addresses to anyone on your home network, so keep the server at home and do not open its port to the internet. It has no sign-in. It answers only when it is opened by an IP address or a home name, and never shows your API key.

### Home Assistant

Put this in `configuration.yaml`, with the name of a channel you added:

```yaml
rest:
  - resource: http://192.168.1.20:8077/now.json
    scan_interval: 60
    sensor:
      - name: "BBC One now"
        value_template: >-
          {{ (value_json.channels["BBC One"].now or {}).title
             | default("Nothing listed") }}
```

For cards and a calendar without this server, there is a [Home Assistant integration](https://github.com/TVGuideAPI-com/home-assistant-tv-guide).

## Use the file in your player

These steps are for the file, without the server. Give your player the full path of the file. If it asks which channel is which, match them by name. Each channel is in the file under its name and its id.

### Jellyfin and Emby

Dashboard, Live TV, then add a TV guide data provider, choose XMLTV and enter the path of `guide.xml`. Then refresh the guide data.

The channel ids never change, so what you match in Jellyfin stays matched after every refresh.

### Kodi

In the settings of the PVR IPTV Simple Client add-on, open EPG, choose Local path and pick `guide.xml`.

### TVheadend

Turn on the External XMLTV grabber under Configuration, Channel / EPG, EPG Grabber Modules. Then send it the file, with the socket path that page shows:

```bash
socat - UNIX-CONNECT:/path/shown/there/xmltv.sock < guide.xml
```

### Plex

While setting up the DVR, choose to use an XMLTV guide in place of the built-in one, and enter the path.

## Keep it up to date

`xmltv-guide serve` does this by itself. For the file, run the command once or twice a day. On Linux or macOS, add a line like this with `crontab -e`:

```
17 4 * * * xmltv-guide --out /srv/tv/guide.xml --days 7
```

On Windows, use Task Scheduler with the same command. The file is replaced in one step, so a player never reads half of one, and it is left alone if nothing comes back.

For a container or a server with nobody at the keyboard, set `TVG_KEY` and name the channels:

```bash
TVG_KEY=... xmltv-guide --channels ch_jw83a3xg,ch_wpx7mszs --out /srv/tv/guide.xml.gz --json
```

## When is the next episode on?

```bash
xmltv-guide next "EastEnders" "Casualty" --country GB
xmltv-guide next "The Simpsons" --country US --time-zone America/New_York
```

It looks through the guides of a whole country, up to 14 days ahead, and says when the next new episode of each show is on and on which channels. Repeats are told apart from new episodes. Your own channels need not be set up for it. This show and these channels are made up:

```text
Harbour   Six   Running

  Next    Mon 30 Nov, 19:00  S3 E10, The Storm
                             Six, Six HD   later on Six +1
  Then    Wed 2 Dec, 19:00   S3 E11, The Long Way Home
                             Six

  Also on 3 more times with an episode that is not new, first Mon 30 Nov, 16:00, Seven. Add --repeats to see them.

Times are in Europe/London.
```

- **New means that the guide says so,** or that the episode is on for the first time that day. A foreign show can be new to your country and years old at home. Only the guide's own mark finds those.
- **Channels that show it together are one time.** The HD twin and the regional versions stand on one line, and a channel that shows everything an hour later stands behind it.
- **With no new episode in the guides,** it gives the next one in the show's own list that has a date.
- **When several shows share a name,** it says which one it took. Put the year behind the name to choose: `"The Office (2005)"`.

`--calendar shows.ics` writes the new episodes to a file for the calendar of your phone or computer. Run it again next week for new days.

Coming guides need a [paid plan](https://tvguideapi.com/pricing). With a free key you get the next episode with a date, if the show has one, and no time or channel.

## Every option

| Command | What it does |
|---|---|
| `xmltv-guide` | Writes the guide for the channels you kept |
| `xmltv-guide add "BBC One" -c GB` | Finds a channel and keeps it |
| `xmltv-guide list` | The channels you kept, with their ids |
| `xmltv-guide remove "BBC One"` | Drops one, by name or id |
| `xmltv-guide key` | Changes the API key |
| `xmltv-guide serve` | Keeps the guide fresh and gives it to every player at home |
| `xmltv-guide next "Show"` | Says when the next new episode is on. Name as many shows as you like |

| Option | |
|---|---|
| `-o`, `--out FILE` | Where to write it. A name ending in `.gz` is compressed. `guide.xml` when left out |
| `-d`, `--days N` | Days ahead, 1 to 14. 7 when left out |
| `--channels IDS` | Channel ids for this run only, separated by commas |
| `--json` | Prints a summary as JSON and never asks anything |

| For `serve` | In Docker | |
|---|---|---|
| `--port N` | `PORT` | Where it listens. 8077 when left out |
| `--host ADDRESS` | `HOST` | `127.0.0.1` for this computer only. The whole house when left out |
| `--playlist FILE` | `PLAYLIST` | An M3U playlist, as a file or an address |
| `--country XX` | `COUNTRY` | Two letters, for finding the channels of the playlist |
| `--every HOURS` | `EVERY` | Hours from one guide to the next. 24 when left out |
| `--days N`, before `serve` | `DAYS` | Days ahead, 1 to 14. 7 when left out |
| | `HOSTS` | More names it may be opened by, separated by commas, if you use a name of your own |

| For `next` | |
|---|---|
| `-c`, `--country XX` | The country where you watch. The one of your channels when left out |
| `-d`, `--days N` | Days ahead, 1 to 14. 14 when left out |
| `-n`, `--episodes N` | How many new episodes of each show at most. 3 when left out |
| `-r`, `--repeats` | Also every showing that is not new |
| `-z`, `--time-zone ZONE` | Times in this zone, such as `Europe/London`, in place of this computer's |
| `--calendar FILE` | Writes the new episodes to a calendar file |

The key and channels are kept in `~/.config/xmltv-guide/config.json`, or `%APPDATA%\xmltv-guide` on Windows, readable only by you. `TVG_KEY` is used first when it is set. The exit code is 0 when the file was written and 1 when it was not.

## What is in the file

Standard XMLTV, with every time in UTC so summer time cannot shift it.

| For each programme | |
|---|---|
| Title and description | In the channel's own language as well, where it is known |
| Episode | Name, season and number, as `S41E07` and in the `xmltv_ns` form that series recording needs |
| Category, picture, first shown date | Where they are known |
| New, premiere, repeat, last chance | So a recorder can skip repeats |

## Endpoints it uses

| Endpoint | For |
|---|---|
| [`GET /v1/channels/search`](https://tvguideapi.com/documentation/channels-search) | Finding a channel by name, and each channel of your playlist once |
| [`GET /v1/channels/{id}`](https://tvguideapi.com/documentation/channels-id) | A channel's names and logo, when you use `--channels` |
| [`GET /v1/guide`](https://tvguideapi.com/documentation/guide) | The listings, 20 channels and 3 days a call |
| [`GET /v1/usage`](https://tvguideapi.com/documentation/usage) | Your plan and what is left |
| [`GET /v1/shows/search`](https://tvguideapi.com/documentation/shows-search) | `next`: finding each show |
| [`GET /v1/countries/{country}/channels`](https://tvguideapi.com/documentation/countries-country-channels) | `next`: the names of the channels, five hundred a call |
| [`GET /v1/shows/{id}/airings`](https://tvguideapi.com/documentation/shows-id-airings) | `next`: once for each show |
| [`GET /v1/episodes/{id}`](https://tvguideapi.com/documentation/episodes-id) | `next`: each new episode, and up to twelve that the guide does not call new |
| [`GET /v1/shows/{id}/episodes`](https://tvguideapi.com/documentation/shows-id-episodes) | `next`: only when no new episode is in the guides |

Twelve channels for a week take 4 calls. To build something of your own, there are clients for [Python](https://github.com/TVGuideAPI-com/python-sdk), [JavaScript](https://github.com/TVGuideAPI-com/javascript-sdk), [PHP](https://github.com/TVGuideAPI-com/php-sdk) and [Java](https://github.com/TVGuideAPI-com/java-sdk).

## Questions

**Where do I get TV guide data for Jellyfin?** Jellyfin calls them TV guide data providers, and one of its choices is XMLTV, as a file or a web address. This tool makes either for the channels you choose: [the address](#connect-a-player) or [the file](#jellyfin-and-emby).

**Is there free TV guide data for Jellyfin in it?** Not for today. With a free key you find your channels and get yesterday's guide, to try it out. A guide for today and the days ahead needs the [Live plan](https://tvguideapi.com/pricing).

**Does it include the channels themselves?** No. It is the guide only: what is on and when. The streams or the aerial are yours.

**Can Kodi, Jellyfin and Plex share one guide?** Yes. Run `xmltv-guide serve` on one computer at home and give each of them the same address. It is one set of API calls, however many players read it.

**Which channels are there?** Search by name with `xmltv-guide add`. The [coverage page](https://tvguideapi.com/coverage) shows every country.

**Does `next` know streaming?** No. It reads TV guides, so it knows what is broadcast.

**`next` found no new episode, and I know there is one.** The guide may not name it yet, or may not say which episode it is. `--repeats` lists every showing, those too.

**My player shows the wrong hour.** The file is in UTC, and players change it to your own time. Check the time zone on the server the player runs on.

**A channel has no listings.** The tool names it at the end of the run. Try another version of the channel with `add`, or tell us on the [support page](https://tvguideapi.com/support).

## Licence

The code is MIT licensed, see [LICENSE](LICENSE). The listings are under the [API's terms](https://tvguideapi.com/terms).
