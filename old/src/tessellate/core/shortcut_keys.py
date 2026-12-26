"""The keyboard shortcuts as the person set them, for the words the server writes.

The table is `DEFAULT_SHORTCUTS` in frontend/js/settings-wiring.js, read from the file the page
itself loads, so there is no second one. What the person changed lives in their browser and comes
with each request as `X-Shortcuts` ("mac " on a Mac, then the changed keys as URL-encoded JSON);
`ShortcutScope` (api/shortcut_scope.py) hands it over for that request alone.

Help text names an action, never its keys: `{keys:palette}`. `fill` writes the keys in, and
`Topic` does it whenever a topic is read, so nothing that quotes the help has to know. The names
of things are written in the same way (`{name:searchModels}`, core/names.py).
"""

from __future__ import annotations

import contextlib
import json
import re
from contextvars import ContextVar
from functools import lru_cache
from urllib.parse import unquote

from tessellate.core import limits, names
from tessellate.core.paths import bundle_root

#: (on a Mac, the keys the person changed): the default is a page that changed nothing.
_SCOPE: ContextVar[tuple[bool, dict[str, str]]] = ContextVar("shortcut_keys", default=(False, {}))
_ROW = re.compile(r'^[^\S\n]*(\w+):\s*\{\s*keys:\s*"([^"]+)",\s*label:\s*"([^"]+)"', re.M)
_TOKEN = re.compile(r"\{keys:(\w+)(?:\|([^}]+))?\}")
#: Words that only bring the keys in: " (Ctrl+P)", " (or Ctrl+K)", ", or Ctrl+Z." and ", Alt+L)". They go with them.
_ASIDE = re.compile(r" \((?:or )?\{keys:(\w+)\}\)|,? or \{keys:(\w+)\}(?=[),.;])|, \{keys:(\w+)\}(?=\))")
#: What a combination can look like: modifiers, then one key or a named one. The value reaches
#: answers and prompts, so nothing else in the header does.
_COMBO = re.compile(r"(?:(?:Ctrl|Alt|Shift)\+){0,3}(?:[^\W_]|[!-/:-@\[-`{-~]|[A-Z][A-Za-z]{1,10}\d?|F\d{1,2})")
_HEADER_MAX = 4000
#: What stands where the keys would, once the person removed them: the thing itself where the help
#: uses its keys as its name, else that there are none.
_UNSET = {"palette": "the command palette", "undo": "Undo", "redo": "Redo", "findAnything": "Find anything"}
_MAC = {
    "Ctrl": "⌘", "Alt": "⌥", "Shift": "⇧", "Enter": "Return",
}  # fmt: skip


@lru_cache(maxsize=1)
def _table() -> dict[str, tuple[str, str]]:
    """Every action: the keys the app comes with, and what its row in Shortcuts says."""
    try:
        source = (bundle_root() / "frontend" / "js" / "settings-wiring.js").read_text(encoding="utf-8")
    except OSError:
        return {}
    block = source.partition("const DEFAULT_SHORTCUTS")[2].partition("\n};")[0]
    return {action: (keys, says) for action, keys, says in _ROW.findall(block)}


@lru_cache(maxsize=1)
def defaults() -> dict[str, str]:
    """Every action and the keys the app comes with."""
    return {action: keys for action, (keys, _says) in _table().items()}


def current() -> tuple:
    """What this request was sent with, as a key for anything kept between requests."""
    mac, changed = _SCOPE.get()
    return mac, names.technical(), *sorted(changed.items())


def parse(header: str) -> tuple[bool, dict[str, str]]:
    """The scope a header describes; anything it should not hold is left out."""
    mac, _, rest = header.partition(" ") if header.startswith("mac") else ("", "", header)
    if not rest or len(rest) > _HEADER_MAX:
        return bool(mac), {}
    try:
        saved = json.loads(unquote(rest))
    except ValueError:
        return bool(mac), {}
    if not isinstance(saved, dict):
        return bool(mac), {}
    known = defaults()
    return bool(mac), {
        action: keys
        for action, keys in saved.items()
        if action in known and isinstance(keys, str) and (keys == "" or _COMBO.fullmatch(keys))
    }


@contextlib.contextmanager
def scope(header: str):
    token = _SCOPE.set(parse(header))
    try:
        yield
    finally:
        _SCOPE.reset(token)


def label(keys: str, *, mac: bool) -> str:
    """The keys as the platform writes them: `chordLabel` (prefs.js), held equal by a test."""
    keys = keys.replace("Arrow", "")
    if not mac or not keys:
        return keys
    #: The key itself may be a plus sign, so only the modifiers in front are split off.
    mods = re.match(r"(?:(?:Ctrl|Alt|Shift)\+)*", keys)[0]
    key = keys[len(mods):]
    return "".join(_MAC[m] for m in ("Alt", "Shift", "Ctrl") if m in mods) + _MAC.get(key, key)


def hint(action: str) -> str:
    """The keys of an action for this person, or "" when they removed them."""
    mac, changed = _SCOPE.get()
    return label(changed.get(action, defaults().get(action, "")), mac=mac)


def brackets(action: str) -> str:
    """" (Ctrl+P)" after a name, or nothing when the action has no keys."""
    keys = hint(action)
    return f" ({keys})" if keys else ""


#: A chord the text typed, for a key no one can change (`prefs.chordsIn` in the page).
_TYPED = re.compile(r"\b(?:(?:Ctrl|Alt|Shift)\+)+(?:\w+|[^\s\w)])|\bCtrl\b")


def _as_mac(text: str) -> str:
    if not _SCOPE.get()[0]:
        return text
    text = re.sub(r"Ctrl/Cmd|Cmd/Ctrl", "Ctrl", text)
    return _TYPED.sub(lambda m: label(m[0], mac=True), text)


def fill(text: str) -> str:
    """`{keys:palette}` written as the keys: "the palette ({keys:palette})" loses its brackets when
    there are none, and a bare one says the thing instead (`_UNSET`, or its own: `{keys:palette|Commands}`)."""
    text = _as_mac(limits.fill(names.fill(text)))
    if "{keys:" not in text:
        return text

    text = _ASIDE.sub(lambda m: m[0] if hint(m[m.lastindex]) else "", text)
    return _TOKEN.sub(lambda m: hint(m[1]) or m[2] or _UNSET.get(m[1], "(no key set)"), text)


def by_name(question: str) -> str:
    """A question naming a key the person set ("what does Ctrl+Alt+J do") names the action instead:
    the help and the model know the keys the app comes with, not that one."""
    for action, keys in _SCOPE.get()[1].items():
        if "+" not in keys:
            continue
        mods = {"Ctrl": "(?:ctrl|control|cmd|command|⌘)", "Alt": "(?:alt|option|⌥)", "Shift": "(?:shift|⇧)"}
        parts = [mods.get(part) or re.escape(part.replace("Arrow", "")) for part in keys.split("+")]
        typed = r"(?<!\w)" + r"[\s+-]{0,3}".join(parts) + r"(?!\w)"
        question = re.sub(typed, lambda _m, says=_table()[action][1]: f"“{says}”", question, flags=re.I)
    return question


class Topic(dict):
    """A help topic whose text, path and steps are read with the person's own keys in it."""

    def __getitem__(self, key):  # noqa: ANN001, ANN204  # a dict's own signature
        value = super().__getitem__(key)
        if key == "steps":
            return tuple(fill(step) for step in value)
        if key == "badge" and value and "{" in value["label"]:
            return {**value, "label": fill(value["label"])}
        return fill(value) if key in ("title", "body", "page", "path") else value

    def get(self, key, default=None):  # noqa: ANN001, ANN201
        return self[key] if key in self else default
