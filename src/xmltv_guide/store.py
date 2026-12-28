"""The key and the chosen channels, kept in one small file in the user's own folder."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any


def path() -> Path:
    if os.environ.get("XMLTV_GUIDE_CONFIG"):
        return Path(os.environ["XMLTV_GUIDE_CONFIG"])
    base = os.environ.get("APPDATA") if os.name == "nt" else os.environ.get("XDG_CONFIG_HOME")
    return (Path(base) if base else Path.home() / ".config") / "xmltv-guide" / "config.json"


def load() -> dict[str, Any]:
    try:
        got = json.loads(path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        got = {}
    got = got if isinstance(got, dict) else {}
    return {"key": str(got.get("key") or ""), "country": str(got.get("country") or ""),
            "channels": [c for c in got.get("channels") or [] if isinstance(c, dict) and c.get("id")],
            "map": {str(k): v for k, v in (got.get("map") or {}).items() if isinstance(v, dict) and v.get("name")}}


def save(config: dict[str, Any]) -> None:
    p = path()
    p.parent.mkdir(parents=True, exist_ok=True)
    # Made readable by its owner only, before the key goes in.
    with os.fdopen(os.open(p, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as f:
        json.dump(config, f, indent=2, ensure_ascii=False)
    if os.name != "nt":
        os.chmod(p, 0o600)
