# XMLTV guide: a TV guide file for Kodi, Jellyfin and TVheadend

One command that writes an XMLTV guide (EPG) for the TV channels you choose, up to 14 days ahead, ready for Kodi, Jellyfin, Emby, Plex, TVheadend and IPTV players. The listings come from the [TV Guide API](https://tvguideapi.com), so there are no web pages to break: channels in 189 countries, with episodes, pictures and descriptions.

[TV Guide API](https://tvguideapi.com) · [Get a free key](https://tvguideapi.com/documentation/free-key) · [Plans](https://tvguideapi.com/pricing) · [Documentation](https://tvguideapi.com/documentation) · [Support](https://tvguideapi.com/support)

```bash
xmltv-guide add "BBC One" --country GB
xmltv-guide --out guide.xml --days 7
```

> **What a free key does.** A free key reads yesterday's listings, so with one this tool writes yesterday's guide. That is enough to see that it loads in your player. Today and the next 14 days come with the [Live plan](https://tvguideapi.com/pricing), with the same command.

## Contents

- [Install](#install)
- [Your first guide](#your-first-guide)
- [Use it in your player](#use-it-in-your-player): [Jellyfin and Emby](#jellyfin-and-emby) · [Kodi](#kodi) · [TVheadend](#tvheadend) · [Plex](#plex)
- [Keep it up to date](#keep-it-up-to-date)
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

## Use it in your player

Give your player the full path of the file. If it asks which channel is which, match them by name. Each channel is in the file under its name and its id.

### Jellyfin and Emby

Dashboard, Live TV, then add a TV guide data provider, choose XMLTV and enter the path of `guide.xml`. Then refresh the guide data.

Jellyfin wants a file or a plain web address, and the API takes its key in a header only. So let this tool save the file, and point Jellyfin at it. The channel ids never change, so what you match in Jellyfin stays matched after every refresh.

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

Run it once or twice a day. On Linux or macOS, add a line like this with `crontab -e`:

```
17 4 * * * xmltv-guide --out /srv/tv/guide.xml --days 7
```

On Windows, use Task Scheduler with the same command. The file is replaced in one step, so a player never reads half of one, and it is left alone if nothing comes back.

For a container or a server with nobody at the keyboard, set `TVG_KEY` and name the channels:

```bash
TVG_KEY=... xmltv-guide --channels ch_jw83a3xg,ch_wpx7mszs --out /srv/tv/guide.xml.gz --json
```

## Every option

| Command | What it does |
|---|---|
| `xmltv-guide` | Writes the guide for the channels you kept |
| `xmltv-guide add "BBC One" -c GB` | Finds a channel and keeps it |
| `xmltv-guide list` | The channels you kept, with their ids |
| `xmltv-guide remove "BBC One"` | Drops one, by name or id |
| `xmltv-guide key` | Changes the API key |

| Option | |
|---|---|
| `-o`, `--out FILE` | Where to write it. A name ending in `.gz` is compressed. `guide.xml` when left out |
| `-d`, `--days N` | Days ahead, 1 to 14. 7 when left out |
| `--channels IDS` | Channel ids for this run only, separated by commas |
| `--json` | Prints a summary as JSON and never asks anything |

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
| [`GET /v1/channels/search`](https://tvguideapi.com/documentation/channels-search) | Finding a channel by name |
| [`GET /v1/channels/{id}`](https://tvguideapi.com/documentation/channels-id) | A channel's names and logo, when you use `--channels` |
| [`GET /v1/guide`](https://tvguideapi.com/documentation/guide) | The listings, 20 channels and 3 days a call |
| [`GET /v1/usage`](https://tvguideapi.com/documentation/usage) | Your plan and what is left |

Twelve channels for a week take 4 calls. To build something of your own, there are clients for [Python](https://github.com/TVGuideAPI-com/python-sdk), [JavaScript](https://github.com/TVGuideAPI-com/javascript-sdk), [PHP](https://github.com/TVGuideAPI-com/php-sdk) and [Java](https://github.com/TVGuideAPI-com/java-sdk).

## Questions

**Where do I get TV guide data for Jellyfin?** Jellyfin calls them TV guide data providers, and one of its choices is an XMLTV file. This tool writes that file for the channels you choose. [Setting it up](#jellyfin-and-emby) takes a minute.

**Is there free TV guide data for Jellyfin in it?** Not for today. With a free key you find your channels and get yesterday's guide, to try it out. A guide for today and the days ahead needs the [Live plan](https://tvguideapi.com/pricing).

**Does it include the channels themselves?** No. It is the guide only: what is on and when. The streams or the aerial are yours.

**Which channels are there?** Search by name with `xmltv-guide add`. The [coverage page](https://tvguideapi.com/coverage) shows every country.

**My player shows the wrong hour.** The file is in UTC, and players change it to your own time. Check the time zone on the server the player runs on.

**A channel has no listings.** The tool names it at the end of the run. Try another version of the channel with `add`, or tell us on the [support page](https://tvguideapi.com/support).

## Licence

The code is MIT licensed, see [LICENSE](LICENSE). The listings are under the [API's terms](https://tvguideapi.com/terms).
