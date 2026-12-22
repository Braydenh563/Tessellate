"""What it learned about your writing (L-documents-2680): the word-suggestion weights, and the ladders answer style steps along.

The weights are the `word_tune` preference (documents-complete.js learns them), so this source reads and writes
the config, not the session. A style step is another saved preference in `chat_directives`' own words.
"""

from __future__ import annotations

import re

from sqlalchemy.orm import Session

from tessellate.ai import adapt, adapt_store, chat_directives
from tessellate.core import deps

#: The same step, clamp and floor as `TUNE` in documents-complete.js (a taken suggestion adds `_STEP`).
_STEP, _MAX, _FLOOR, _CAP = 0.8, 4.0, 0.04, 300
_WORD = re.compile(r"[\w'\u2019-]{1,40}")

#: Lowest first; `_LABELS` names the step down and the step up.
_LADDERS = (("brief", "normal", "detailed"), ("friendly", "formal"), ("serious", "playful"))
_LABELS = (("Shorter answers", "Longer answers"), ("Friendlier", "More formal"), ("No jokes", "More playful"))

CHOICES = tuple((key, s.label[:1].upper() + s.label[1:]) for key, s in chat_directives.SPECS.items())


def spec(key: str) -> chat_directives.Spec:
    if key not in chat_directives.SPECS:
        raise adapt.Unsupported("Pick one of the styles listed.")
    return chat_directives.SPECS[key]


def _place(content: str) -> tuple[int, int] | None:
    for key in chat_directives.targets(str(content or "")):
        for n, ladder in enumerate(_LADDERS):
            if key in ladder:
                return n, ladder.index(key)
    return None


def ways(content: str) -> dict[str, str]:
    found = _place(content)
    if found is None:
        return {}
    n, at = found
    out = {"less": _LABELS[n][0]} if at > 0 else {}
    if at < len(_LADDERS[n]) - 1:
        out["more"] = _LABELS[n][1]
    return out


def next_key(content: str, step: int) -> str:
    found = _place(content)
    if found is None or not 0 <= found[1] + step < len(_LADDERS[found[0]]):
        raise adapt.Unsupported("That can't go any further that way.")
    return _LADDERS[found[0]][found[1] + step]


def _weights() -> dict[str, float]:
    return dict(deps.get_config().get_preference("word_tune", {}) or {})


def _put(weights: dict[str, float]) -> None:
    kept = {word: max(-_MAX, min(_MAX, value)) for word, value in weights.items() if abs(value) >= _FLOOR}
    deps.get_config().set_preference("word_tune", kept)


def _write(weights: dict[str, float]):  # noqa: ANN202
    """Save, and hand back the undo (of these words only: the page goes on learning others)."""
    return adapt_store.undoable(f"{deps.get_config().data_dir}:word_tune", _weights, _put, lambda: _put(weights))


def _clean(text: str) -> str:
    word = str(text or "").strip().lower()
    if not _WORD.fullmatch(word):
        raise adapt.Unsupported("Use a single word, up to 40 letters.")
    return word


def _known(word: str) -> dict[str, float]:
    weights = _weights()
    if word not in weights:
        raise adapt.Unknown("That isn't something it learned.")
    return weights


def _list(session: Session) -> list[dict]:
    out = []
    for word, value in sorted(_weights().items(), key=lambda kv: (-kv[1], kv[0])):
        why = "Suggested more often: you took it." if value > 0 else "Suggested less often: you typed past it or took it back."
        item = {"id": word, "text": word, "why": why, "less": "Suggest less often"}
        if value < _MAX:
            item["more"] = "Suggest more often"
        if value <= -_MAX:
            del item["less"]
        out.append(item)
    return out


def _add(session: Session, text: str):  # noqa: ANN202
    weights = _weights()
    word = _clean(text)
    if word not in weights and len(weights) >= _CAP:
        raise adapt.Unsupported("The list is full. Remove a word first.")
    return _write({**weights, word: max(weights.get(word, 0), _STEP)})


def _edit(session: Session, word: str, text: str):  # noqa: ANN202
    weights = _known(word)
    value = weights.pop(word)
    return _write({**weights, _clean(text): value})


def _adjust(session: Session, word: str, step: int):  # noqa: ANN202
    weights = _known(word)
    value = round(max(-_MAX, min(_MAX, weights[word] + step * _STEP)), 3)
    #: A step that lands on neutral goes one past it: a neutral word is dropped, and its row with it (L-general-2790).
    weights[word] = value if abs(value) >= _FLOOR else step * _STEP
    return _write(weights)


def _remove(session: Session, word: str):  # noqa: ANN202
    weights = _known(word)
    del weights[word]
    return _write(weights)


def _reset(session: Session):  # noqa: ANN202
    count = len(_weights())
    return count, _write({})


adapt.register("words", "Word suggestions", why="Words you took or typed past.", list=_list, add=_add, edit=_edit,
               adjust=_adjust, remove=_remove, reset=_reset, order=1, group="writing")
