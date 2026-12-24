"""What the tool prints, and the list picked from with the arrow keys."""

from __future__ import annotations

import os
import sys
from typing import Any, Callable, Optional

COLOUR = {"blue": "34", "green": "32", "red": "31", "dim": "90", "pick": "7"}


def paint(text: str, colour: str) -> str:
    plain = os.environ.get("NO_COLOR") is not None or not sys.stderr.isatty()
    return text if plain else f"\033[{COLOUR[colour]}m{text}\033[0m"


def say(text: str = "") -> None:
    """Everything meant for a person goes to stderr, so --json stays clean."""
    print(text, file=sys.stderr, flush=True)


def panel(title: str, rows: list[tuple[str, str]]) -> None:
    wide = max(len(a) for a, _ in rows)
    inside = max(len(title) + 2, *(wide + len(b) + 3 for _, b in rows))
    say(paint(f"╭─ {title} " + "─" * (inside - len(title) - 1) + "╮", "blue"))
    for a, b in rows:
        say(f"{paint('│', 'blue')} {paint(a.ljust(wide), 'dim')}  {b.ljust(inside - wide - 1)}{paint('│', 'blue')}")
    say(paint("╰" + "─" * (inside + 2) + "╯", "blue"))


def progress(done: int, of: int) -> None:
    if not sys.stderr.isatty():
        return
    full = round(24 * done / of) if of else 24
    sys.stderr.write(f"\r  {paint('█' * full, 'blue')}{paint('░' * (24 - full), 'dim')}  {done} of {of} calls" + ("\n" if done == of else ""))
    sys.stderr.flush()


def _key() -> str:
    """One key press: up, down, space, enter, quit, or something else."""
    if os.name == "nt":
        import msvcrt

        first: str = msvcrt.getwch()  # type: ignore[attr-defined,unused-ignore]
        if first in ("\x00", "\xe0"):
            return {"H": "up", "P": "down"}.get(msvcrt.getwch(), "")  # type: ignore[attr-defined,unused-ignore]
    else:
        import termios
        import tty

        fd = sys.stdin.fileno()
        before = termios.tcgetattr(fd)
        try:
            tty.setcbreak(fd)
            first = os.read(fd, 3).decode("utf-8", "ignore")
        finally:
            termios.tcsetattr(fd, termios.TCSADRAIN, before)
    return {"\x1b[A": "up", "\x1bOA": "up", "k": "up", "\x1b[B": "down", "\x1bOB": "down", "j": "down", " ": "space", "\r": "enter", "\n": "enter",
            "\x1b": "quit", "q": "quit", "\x03": "quit"}.get(first, "")


def choose(title: str, labels: list[str], *, key: Optional[Callable[[], str]] = None, height: int = 12) -> list[int]:
    """Up and down move, space ticks, enter finishes. Enter with nothing ticked takes the line you are on."""
    press, at, top = key or _key, 0, 0
    ticked: set[int] = set()
    say(f"{title}  {paint('up and down move, space ticks, enter finishes', 'dim')}")
    shown = min(height, len(labels))
    while True:
        top = min(max(top, at - shown + 1), at)
        for i in range(top, top + shown):
            line = f" {'✓' if i in ticked else ' '} {labels[i]} "
            say("\033[2K" + (paint(line, "pick") if i == at else line))
        k = press()
        if k == "up":
            at = (at - 1) % len(labels)
        elif k == "down":
            at = (at + 1) % len(labels)
        elif k == "space":
            ticked ^= {at}
        elif k == "enter":
            return sorted(ticked) or [at]
        elif k == "quit":
            return []
        sys.stderr.write(f"\033[{shown}A")


def channel(c: dict[str, Any]) -> str:
    return f"{str(c.get('name') or c['id'])[:38]:<38} {c.get('country') or '':<3} {', '.join(c.get('categories') or [])[:20]}".rstrip()
