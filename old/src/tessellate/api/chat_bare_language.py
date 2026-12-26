"""A bare language word with no note in it is a subject, not a language filter (L-chat-2233)."""
from __future__ import annotations

from sqlalchemy.orm import Session

from tessellate.ai import note_language
from tessellate.api import chat_extra


def is_subject(session: Session, question: str, language: str) -> bool:
    """"Spanish" alone, when no note is in Spanish: search it as a word ("Spanish" the class)."""
    if not note_language.is_bare(question):
        return False
    return not any(not n["archived"] and not n["draft"] and note_language.is_in(n["content"], language) for n in chat_extra._notes(session))
