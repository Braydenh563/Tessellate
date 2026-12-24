"""The opening of a named note (L-chat-742): "what is the first line of About me", "how does Golf begin"."""

from __future__ import annotations

import re
from datetime import date

from tessellate.ai.composer_small import _Answer, _holds, _plain, _result, _stem, _views, user_today
from tessellate.core.lazyre import lazy_compile

_ASK = lazy_compile(
    r"^(?:what(?:'s| is) the (?:first|opening) (?:line|sentence|bit) (?:of|in) (?:my |the )?(?P<a>\S.*?)(?: note)?"
    r"|how does (?:my |the )?(?P<b>\S.*?)(?: note)? (?:start|begin|open)"
    r"|what does (?:my |the )?(?P<c>\S.*?)(?: note)? (?:start|begin|open) with)$",
    re.I,
)


def _words(text: str) -> str:
    return " ".join(re.findall(r"[\w']+", text.lower()))


def _named(views: list, name: str):  # noqa: ANN202
    """The one note titled `name` (all its stems in the title, or the title as written), else None."""
    stems = {_stem(w) for w in _words(name).split()}
    held = [v for v in views if v.titled and all(_holds(st, v.title_words) for st in stems)]
    held = [v for v in held if {_stem(w) for w in v.title_words} == stems] or held
    held = held or [v for v in views if v.titled and _words(v.title) == _words(name)]
    return held[0] if len(held) == 1 else None


def first_line_of(question: str, notes: list[dict], *, today: date | None = None) -> dict | None:
    """The named note's own first line, quoted; None unless exactly one note is titled so."""
    found = _ASK.match(_plain(question))
    name = next((g for g in found.groups() if g), "") if found else ""
    views = _views(notes) if _words(name) else []
    view = _named(views, name) if views else None
    first = next((s for s in view.sentences if s.kind in ("prose", "item", "task")), None) if view else None
    if first is None:
        return None
    out = _Answer({v.id: v for v in views}, today or user_today())
    out.parts.append(("template", "The note "))
    out.name(view)
    out.parts.append(("template", " begins: "))
    out.verbatim = True
    out.q(first, [])
    return _result(out.parts, "what", out.rows)
