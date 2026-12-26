"""What the app calls a thing, in plain words or in the technical ones, for the words the server writes.

The table is in frontend/js/names.js, read from the file the page itself loads, so no name is typed
twice (L-general-8600). A text the server writes names a thing by its key: `{name:searchModels}`, or
`{name:searchModels|low}` inside a sentence. Which of the two names it gets is the person's switch in
Settings, Appearance, which lives in their browser and comes with each request as `X-Names`;
`ShortcutScope` (api/shortcut_scope.py) hands it over for that request alone. Whatever is written
outside a request (a log line, the terminal) gets the plain name.
"""

from __future__ import annotations

import contextlib
import json
import re
from contextvars import ContextVar
from functools import lru_cache

from tessellate.core.paths import bundle_root

_TECHNICAL: ContextVar[bool] = ContextVar("technical_names", default=False)
_TOKEN = re.compile(r"\{name:(\w+(?::[^{}|]+)?)(\|low)?\}")
#: A name that starts with a name of its own keeps its capital inside a sentence (`low` in names.js).
_PROPER = re.compile(r"(?:Atlas|MCP)\b")


@lru_cache(maxsize=1)
def table() -> dict[str, tuple[str, str]]:
    """Every key with its plain name and its technical one."""
    source = (bundle_root() / "frontend" / "js" / "names.js").read_text(encoding="utf-8")
    rows = json.loads("{" + source.partition("const TABLE = {")[2].partition("\n  };")[0] + "}")
    return {key: (plain, technical) for key, (plain, technical) in rows.items()}


def examples() -> dict[str, tuple[str, str]]:
    """The table as a list a person reads: a row made for one of many with a word in place of its %."""
    return {key: pair(f"{key}:Spanish") for key in table()}


def technical() -> bool:
    """Whether this request's person reads the technical names."""
    return _TECHNICAL.get()


@contextlib.contextmanager
def scope(on: bool):
    token = _TECHNICAL.set(on)
    try:
        yield
    finally:
        _TECHNICAL.reset(token)


def pair(key: str) -> tuple[str, str] | None:
    """Both names of a key, `pkgSpelling:Dutch` standing Dutch where the row has its %; None for one not in the table."""
    row, _, word = key.partition(":")
    names = table().get(row)
    return names and tuple(name.replace("%", word) if word else name for name in names)


def say(key: str) -> str:
    return pair(key)[technical()]


def _low(name: str) -> str:
    return name if _PROPER.match(name) else name[0].lower() + name[1:]


def fill(text: str) -> str:
    """A text with each `{name:key}` written as the name this person reads."""
    if "{name:" not in text:
        return text

    def one(m: re.Match[str]) -> str:
        if not pair(m[1]):
            return m[0]  # somebody's own words, a note called `{name:key}`
        return _low(say(m[1])) if m[2] else say(m[1])

    return _TOKEN.sub(one, text)


def plain(text: str) -> str:
    """The same with the plain names whoever asks, for what is stored and read again later."""
    with scope(False):
        return fill(text)


def lowered(text: str) -> str:
    """A label in small letters for the middle of a sentence, its names asked for that way and not spelt wrong."""
    return "".join(f"{{name:{part[1]}|low}}" if isinstance(part, re.Match) else part.lower() for part in _parts(text))


def _parts(text: str) -> list[str | re.Match[str]]:
    """The text cut at its names: each name's match, and what stands between them."""
    parts: list[str | re.Match[str]] = []
    end = 0
    for m in _TOKEN.finditer(text):
        parts += [text[end : m.start()], m]
        end = m.end()
    return [*parts, text[end:]]


class Named:
    """A dataclass field whose text may name something: kept as it is written, read as this person reads it."""

    def __init__(self, default: str | None = None) -> None:
        self._default = default

    def __set_name__(self, owner: type, name: str) -> None:
        self._name = name

    def __get__(self, obj: object, owner: type | None = None) -> str:
        if obj is None and self._default is None:
            raise AttributeError(self._name)  # what tells `dataclass` the field has no default
        if obj is None:
            return self._default
        return fill(obj.__dict__[self._name])

    def __set__(self, obj: object, value: str) -> None:
        obj.__dict__[self._name] = value


def both(text: str) -> list[str]:
    """Both names of everything a text names, for a search that finds a thing by either."""
    return [name for key in dict.fromkeys(m[1] for m in _TOKEN.finditer(text)) for name in pair(key) or ()]
