"""Low power (L-general-997, owner 2026-12-20): what may run on battery and on mains.

Four things, each with a switch per power source (Settings, Low power; all allowed by default):
`animations` (the companion's and Atlas's loops), `art` (the moving background),
`jobs` (background passes) and `warmup` (loading models before they are asked for).
Idle animations rest on any power regardless (`atlas-life.js`, `avatar-buddy-rest`).

The browser is the only part that can read the battery, so it reports `on_battery` to
`POST /power/state`; the last report is kept so the next launch starts from it. A machine
that cannot say is on mains.
"""

from __future__ import annotations

from tessellate.core import deps

ITEMS = ("animations", "art", "jobs", "warmup")
SOURCES = ("battery", "mains")
LAST_KEY = "power_last_on_battery"

_state: dict[str, bool] = {}


def pref_key(item: str, source: str) -> str:
    return f"power_{item}_{source}"


def on_battery() -> bool:
    if "battery" not in _state:
        config = deps.peek_config()
        _state["battery"] = bool(config and config.get_preference(LAST_KEY, False))
    return _state["battery"]


def report(battery: bool) -> None:
    """Record the browser's reading; written to settings only when it changes."""
    battery = bool(battery)
    previous = on_battery()
    _state["battery"] = battery
    config = deps.peek_config()
    if config and previous != battery:
        config.set_preference(LAST_KEY, battery)


def allowed(item: str) -> bool:
    config = deps.peek_config()
    if config is None or item not in ITEMS:
        return True
    source = "battery" if on_battery() else "mains"
    return bool(config.get_preference(pref_key(item, source), True))
