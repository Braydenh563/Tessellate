"""Kanban, XY chart, quadrant and sequence sources by plain rule (L-chat-414).

`composer_mermaid_more` reads the notebook; this writes what it read as Mermaid 12.2 source (the vendored one), with
nothing a line's parser could read differently. Every label goes through `_text`: markdown off, HTML tags out, and
the characters a line uses as separators or comments (`"`, `#`, `;`, `` ` ``, `<`, `>`, `[`, `]`, `{`, `}`, `%%`)
dropped; a quoted label is the only kind of label, except a sequence's alias and message, whose `:` becomes a dash.
"""

from __future__ import annotations

import math
import re

#: A kanban column shows this many cards; past it the last says how many more.
MAX_CARDS = 8
#: An XY chart's bars (the newest periods are kept).
MAX_BARS = 26
MAX_POINTS = 16
MAX_MESSAGES = 16
MAX_PARTICIPANTS = 8
LABEL_CHARS = 60


def _text(words: str, limit: int = LABEL_CHARS) -> str:
    from tessellate.ai import composer_mermaid

    text = re.sub(r"<[^<>]{0,40}>", " ", str(words or ""))
    text = composer_mermaid._words(text)  # noqa: SLF001  # the one markdown-off reader the diagrams share
    text = re.sub(r"[\"`#;<>\[\]{}|\\]", " ", text.replace('"', "'").replace("`", "'"))
    text = re.sub(r"%{2,}", "%", text)
    text = " ".join(text.split()).strip(" -:,")
    if len(text) > limit:
        text = text[: limit - 1].rsplit(" ", 1)[0].rstrip(" ,:") + "…"
    return text


def _quoted(words: str, limit: int = LABEL_CHARS) -> str:
    return f'"{_text(words, limit) or "…"}"'


def kanban(columns: list[tuple[str, list[str]]]) -> str:
    """A column a (name, cards); a column with more than `MAX_CARDS` ends with "and N more"."""
    out, card = ["kanban"], 0
    for n, (name, cards) in enumerate(columns, 1):
        out.append(f"  c{n}[{_quoted(name, 30)}]")
        shown = cards if len(cards) <= MAX_CARDS else [*cards[: MAX_CARDS - 1], f"and {len(cards) - MAX_CARDS + 1} more"]
        for words in shown:
            card += 1
            out.append(f"    k{card}[{_quoted(words)}]")
    return "\n".join(out) + "\n"


def _number(value: float) -> str:
    value = round(float(value), 2)
    return str(int(value)) if value.is_integer() else str(value)


def _top(values: list[float]) -> float:
    """The y axis's top: the largest value rounded up to a round step, so a bar never starts above zero."""
    peak = max([0.0, *values])
    if peak <= 0:
        return 1
    step = 10 ** math.floor(math.log10(peak))
    return math.ceil(peak / step) * step if peak / step > 2 else math.ceil(peak / (step / 5)) * (step / 5)


def xychart(title: str, unit: str, labels: list[str], values: list[float], *, line: bool = False) -> str:
    """One bar (or one point of a line) a label, from zero up."""
    labels, values = labels[-MAX_BARS:], values[-MAX_BARS:]
    axis = ", ".join(_quoted(label, 16) for label in labels)
    out = ["xychart", f"  title {_quoted(title, 60)}", f"  x-axis [{axis}]", f"  y-axis {_quoted(unit, 20)} 0 --> {_number(_top(values))}"]
    out.append(f"  {'line' if line else 'bar'} [{', '.join(_number(v) for v in values)}]")
    return "\n".join(out) + "\n"


def _place(value: float) -> str:
    """A score from 0 to 1 drawn inside the frame, so a point at the edge keeps its label; 0.5 stays the middle."""
    return f"{0.05 + 0.9 * min(1.0, max(0.0, value)):.2f}"


def quadrant(title: str, x_name: str, y_name: str, points: list[tuple[str, float, float]]) -> str:
    """Each point (name, x, y), x and y from 0 to 1; each quadrant named by its two ends."""
    x, y = _text(x_name, 20).lower() or "x", _text(y_name, 20).lower() or "y"
    out = [
        "quadrantChart",
        f"  title {_quoted(title)}",
        f'  x-axis "Low {x}" --> "High {x}"',
        f'  y-axis "Low {y}" --> "High {y}"',
        f'  quadrant-1 "High {x}, high {y}"',
        f'  quadrant-2 "Low {x}, high {y}"',
        f'  quadrant-3 "Low {x}, low {y}"',
        f'  quadrant-4 "High {x}, low {y}"',
    ]
    out += [f"  {_quoted(name, 40)}: [{_place(px)}, {_place(py)}]" for name, px, py in points[:MAX_POINTS]]
    return "\n".join(out) + "\n"


def _said(words: str, limit: int = LABEL_CHARS) -> str:
    """A sequence's alias or message: plain words, a colon read as a dash (the line's own colon is its separator)."""
    return _text(str(words or "").replace(":", " - "), limit) or "…"


def sequence(names: list[str], messages: list[tuple[int, int, str, bool]]) -> str:
    """A participant a name, in order; a message (from, to, words, is a reply), a reply drawn dashed."""
    out = ["sequenceDiagram"] + [f"  participant p{n} as {_said(name, 30)}" for n, name in enumerate(names[:MAX_PARTICIPANTS], 1)]
    for sender, to, words, reply in messages[:MAX_MESSAGES]:
        if max(sender, to) < MAX_PARTICIPANTS:
            out.append(f"  p{sender + 1}{'-->>' if reply else '->>'}p{to + 1}: {_said(words)}")
    return "\n".join(out) + "\n"
