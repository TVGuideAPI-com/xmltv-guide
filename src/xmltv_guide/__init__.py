"""Make an XMLTV guide file for Kodi, Jellyfin, Emby, Plex and TVheadend from the TV Guide API (https://tvguideapi.com)."""

from ._version import __version__
from .api import Api, ApiError
from .guide import build, window

__all__ = ["Api", "ApiError", "build", "window", "__version__"]
