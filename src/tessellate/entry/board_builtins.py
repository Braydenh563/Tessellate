"""The built-in sets of the board's library, read from `frontend/board-library` once per process."""

from __future__ import annotations

import json
import sys
from functools import lru_cache
from pathlib import Path


if getattr(sys, "frozen", False):
    _BUNDLE_ROOT = Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
else:
    _BUNDLE_ROOT = Path(__file__).resolve().parents[3]


BUILTIN_DIR = _BUNDLE_ROOT / "frontend" / "board-library"


INK = "ink"


#: The converted draw.io sets (WHITEBOARD_PLAN decision 4) sit one folder
#: down so the panel's first open does not fetch their 0.37 MB; the panel
#: lists them as closed groups and fetches one when it is opened or searched.
#: Names are the panel's words, not the converter's `mxgraph.*` source name.
SHAPE_SET_NAMES = {
    "drawio-basic": "Basic shapes", "drawio-flowchart": "Flowchart, more",
    "drawio-arrows": "Arrows, more", "drawio-bpmn": "BPMN, more", "drawio-networks": "Cloud and network, more",
}


@lru_cache(maxsize=1)
def _shape_sets() -> list[dict]:
    out = []
    for path in sorted((BUILTIN_DIR / "drawio").glob("*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        key = data.get("key", path.stem)
        out.append({"key": key, "name": SHAPE_SET_NAMES.get(key, data.get("name", key)),
                    "count": len(data.get("items") or []), "path": f"drawio/{path.name}"})
    order = list(SHAPE_SET_NAMES)
    return sorted(out, key=lambda s: order.index(s["key"]) if s["key"] in order else len(order))


@lru_cache(maxsize=1)
def _builtin_index() -> dict[str, dict]:
    """Every built-in entry by `"<set>/<key>"`, read once per process."""
    out: dict[str, dict] = {}
    if not BUILTIN_DIR.is_dir():
        return out
    for path in sorted([*BUILTIN_DIR.glob("*.json"), *(BUILTIN_DIR / "drawio").glob("*.json")]):
        if path.stem in ("index", "icons"):
            continue
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        key = data.get("key", path.stem)
        for entry in data.get("items") or []:
            if isinstance(entry.get("payload"), dict):
                entry = {**entry, "payload": {**entry["payload"], "items": drawings_under_cards(entry["payload"].get("items") or [])}}
            out[f"{key}/{entry['key']}"] = {**entry, "set": SHAPE_SET_NAMES.get(key, data.get("name", path.stem))}
    return out


def drawings_under_cards(items: list) -> list:
    """A stencil drawn when drawings were one layer under every card keeps
    that look (WHITEBOARD_PLAN decision 43, the owner 2026-10-27: "each
    stroke stacks"). The built-in sets give a drawing z 5 and a card z 1, so
    with one order a shape would now cover the words on it: its drawings
    move under its lowest card, their own order kept. A stencil with no card
    or no drawing, or drawings already under the cards, is unchanged."""
    zs = lambda rows: [int(i.get("z") or 0) for i in rows]  # noqa: E731
    drawings = [i for i in items if isinstance(i, dict) and i.get("kind") == "sketch"]
    cards = [i for i in items if isinstance(i, dict) and i.get("kind") != "sketch" and i.get("type") != "frame"]
    if not drawings or not cards or max(zs(drawings)) < min(zs(cards)):
        return items
    shift = max(zs(drawings)) - min(zs(cards)) + 1
    return [{**i, "z": int(i.get("z") or 0) - shift} if i in drawings else i for i in items]


@lru_cache(maxsize=1)
def _icons() -> dict[str, str]:
    path = BUILTIN_DIR / "icons.json"
    try:
        return json.loads(path.read_text(encoding="utf-8")).get("icons") or {}
    except (OSError, ValueError):
        return {}


def _builtin(key: str) -> dict | None:
    if key.startswith("icons/"):
        name = key.split("/", 1)[1]
        d = _icons().get(name)
        if not d:
            return None
        return {
            "key": name, "kind": "element", "name": name.replace("-", " ").capitalize(), "tags": ["icon"], "set": "Icons",
            "payload": {"box": {"w": 96, "h": 96}, "items": [{
                "key": "i", "kind": "sketch", "z": 5,
                "data": {"d": d, "shape": "custom", "icon": name, "color": INK, "width": 0, "fill": INK, "fillOpacity": 1, "noStroke": True},
            }], "links": []},
        }
    return _builtin_index().get(key)


def _builtin_set_names() -> list:
    try:
        return json.loads((BUILTIN_DIR / "index.json").read_text(encoding="utf-8")).get("sets", [])
    except (OSError, ValueError):
        return []


def _builtin_matches(matches, words: list[str], kind: str | None) -> list[dict]:  # noqa: ANN001
    """Built-in entries (static files) that fit the search, at most 200: the
    sets' entries first, then the icons, which only a word search reaches and
    only when elements are wanted."""
    found = []
    for key, entry in _builtin_index().items():
        if kind and entry.get("kind", "element") != kind:
            continue
        if matches(entry.get("name", ""), entry.get("tags") or []):
            found.append({"key": key, "name": entry.get("name"), "set": entry.get("set"), "kind": entry.get("kind", "element")})
    if words and (not kind or kind == "element"):
        for name in _icons():
            if matches(name.replace("-", " "), ["icon"]):
                found.append({"key": f"icons/{name}", "name": name.replace("-", " ").capitalize(), "set": "Icons", "kind": "element"})
                if len(found) > 200:
                    break
    return found[:200]
