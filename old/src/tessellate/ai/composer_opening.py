"""A note asked for by its opening words: "what is the note that starts Karen asked me" (L-chat-1666). The match
is on the note's first line (a title-less note's own opening) or the first line under its heading."""

from __future__ import annotations

import re

from tessellate.core.lazyre import lazy_compile

_ASK = lazy_compile(r"^(?:what|which)(?:'s|’s| is| was)? (?:the |that |my )?(?:note|entry)(?: that| which)? (?:starts?|begins?|opens?)(?: with)? (?P<p>[^?]{3,80})\??$", re.I)


def asked(question: str) -> str | None:
    """The opening words the question names, or None."""
    m = _ASK.match(re.sub(r"\s+", " ", question or "").strip())
    return re.sub(r"[\W_]+", " ", m.group("p").strip("\"'“”‘’ ")).lower().strip() if m else None


def _lines(view) -> list[str]:  # noqa: ANN001
    own = [ln.strip() for ln in str(view.note.get("content") or "").splitlines() if ln.strip()]
    return [re.sub(r"[\W_]+", " ", re.sub(r"^#+\s*", "", ln)).lower().strip() for ln in own[:2]]


def find(question: str, views: list):  # noqa: ANN201
    """The (view, sentence) whose first line starts with the words, or None."""
    words = asked(question)
    for view in views if words else []:
        if view.sentences and any(ln.startswith(words) for ln in _lines(view)):
            return view, next((s for s in view.sentences if s.text.lower().lstrip("#* ").startswith(words.split(" ")[0])), view.sentences[0])
    return None


def answer(out, question: str, views: list, title, trim, cite) -> bool:  # noqa: ANN001
    """Say which note opens that way, naming it with `title`, shortening with `trim` and citing with `cite`; False, with `out` untouched, when none does."""
    hit = find(question, views)
    if hit is None:
        return False
    out.lines.append(f"That is {title(hit[0])}: {trim(hit[1].text)}")
    cite(out, hit[0], hit[1], hit[1].text)
    return True
