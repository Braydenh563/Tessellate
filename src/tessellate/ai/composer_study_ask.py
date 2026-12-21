"""What to study on a subject is read from its notes' own lines, not as a checklist to tick (L-chat-1894)."""

from __future__ import annotations

import re

from tessellate.core.lazyre import lazy_compile

_TO_STUDY = lazy_compile(r"\bto (?:study|revise|learn|prepare|review|brush up)\b", re.I)


def reads_notes(asked: str, named: list) -> bool:  # noqa: ANN001
    """Whether "what do I need to study for X" has no checklist to tick, so its subject's notes answer it (the exam, its weeks)."""
    return bool(_TO_STUDY.search(asked)) and not any(s.kind == "task" for v in named for s in v.sentences)
