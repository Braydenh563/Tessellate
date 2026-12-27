"""What the notes say of a name that is a small word in lower case: "what do I know about IT" (L-chat-8504).

Every other reader drops "it" as a stop word, so the question had no subject and nothing was found. Typed in capitals it
is a name, and it is looked for as typed. Each note that holds it is given by its own words, as the link that opens it.
"""

from __future__ import annotations

import re

from sqlalchemy.orm import Session

from tessellate.ai import cite_marks, realise
from tessellate.ai.tools._common import _visible
from tessellate.core import config, first_line
from tessellate.core.database import Entry
from tessellate.core.sentence_end import SENTENCE_GAP
from tessellate.search.query import STOPWORDS, called

_ABOUT = re.compile(
    r"^(?i:(?:(?:so|and|ok|hey) )?(?:what do i know (?:about|of)|what (?:did|have) i (?:write|written|wrote|say|said|note|noted) (?:down )?(?:about|on)|"
    r"(?:what|which)(?: notes?)? (?:mentions?|is about|are about)|what(?:'s| is) in|tell me about|show(?: me)?|find(?: me)?|summari[sz]e|"
    r"(?:do i have )?(?:any|anything|some|something)(?: notes?)? (?:about|on)|notes? (?:about|on))"
    r" (?:all )?(?:my |the )?)(?P<name>[A-Z]{2,5})(?i: notes?| stuff)?$")
#: As many notes as are told; the rest are counted.
_TOLD = 6


def _sentence(content: str, name: re.Pattern[str]) -> str:
    lines = [part.strip() for line in content.splitlines() for part in SENTENCE_GAP.split(first_line.unmarked(line))]
    return next((line for line in lines if name.search(line)), "")


def name_asked(question: str) -> str:
    """The name such a question asks of ("IT"), or ""."""
    asked = _ABOUT.match(" ".join(str(question or "").split()).rstrip("?!. "))
    return asked["name"] if asked and asked["name"].lower() in STOPWORDS else ""


def answer(session: Session, question: str, today) -> str | None:  # noqa: ANN001
    """The notes that hold the name, newest first; None when the question asks this of no such name, or no note has it."""
    asked = name_asked(question)
    if not asked:
        return None
    name = called(asked)
    rows = session.query(Entry).filter(Entry.content.contains(asked), *_visible()).order_by(Entry.created_at.desc()).all()
    held = [(row, said) for row in rows if (said := _sentence(row.content or "", name))]
    if not held:
        return None
    lines = []
    for row, said in held[:_TOLD]:
        note = {"id": row.id, "content": row.content}
        told = cite_marks.says(note, said.rstrip("."), config.loaded_users_clock(row.created_at).date(), today)
        lines.append(f"- {told[:1].upper()}{told[1:]}.")
    if len(held) == 1:
        return lines[0][2:]
    more = f"\n\n{len(held) - _TOLD} more mention it." if len(held) > _TOLD else ""
    return f"{realise.count_word(len(held)).capitalize()} of your notes mention {asked}, newest first:\n\n" + "\n".join(lines) + more
