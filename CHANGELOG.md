# Changelog

## 1.2.0

- `xmltv-guide next "EastEnders" --country GB`: when the next new episode of a show is on and on which channels, with repeats told apart. It can write the episodes to a calendar file.

## 1.1.0

- `xmltv-guide serve`: one small server at home that makes the guide again every day and gives it to Kodi, Jellyfin, Emby, Plex, TVheadend and Home Assistant from one address, with a page to choose channels on.
- It can read your M3U playlist, find the channels by name, and give the playlist back with the guide linked to it.
- A Dockerfile and a `compose.yaml` to run it in a container.

## 1.0.1

- An answer that breaks off part way is asked for again. Before, the command stopped with an error of Python's own.

## 1.0.0

The first release: one command that writes an XMLTV guide for the channels you choose, up to 14 days ahead.
