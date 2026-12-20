"""A code file found by the characters typed, when the index has no word to ask for (L-documents-296).

`query.search_terms` drops one-character words and everything that is not a word character, which is right for
notes ("I" and "a" name nothing) and wrong for code: `x = 1`, `x`, `=` and `=>` left no term, so the index was
never asked and the finder said nothing while the Library counted the file. When the words leave nothing but the
query holds something that is not a stop word (a lone letter, a symbol, a number beside them), the code files
are read for those characters as typed, in any case. A query with a word in it keeps the index's answer."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from tessellate.core import filetypes
from tessellate.core.database import LIKE_ESCAPE, Document, like_escape
from tessellate.search import hit_facts, query

LIMIT = 50


def wanted(q: str) -> str:
    """The characters to look for, or "": the query, trimmed and unquoted, when no word of it reaches the index
    and one token of it is more than a stop word ("how do I" asks for nothing; "x = 1" asks for itself)."""
    needle = (q or "").strip().strip('"').strip()
    if not needle or query.search_terms(needle):
        return ""
    tokens = needle.lower().split()
    return needle if any(token not in query.STOPWORDS for token in tokens) else ""


def find(session: Session, q: str, kinds: list[str], space: str = "") -> list[dict]:
    """The code files holding `q` as typed, shown as the index shows a code hit; none unless `wanted`."""
    needle = wanted(q)
    if not needle or (kinds and "code" not in kinds):
        return []
    like = f"%{like_escape(needle)}%"
    code = [ft.ext for ft in filetypes.FILE_TYPES if ft.group == "Code"]
    rows = session.scalars(
        select(Document)
        .where(Document.deleted_at.is_(None), Document.is_private.is_(False), Document.file_type.in_(code))
        .where(Document.content.like(like, escape=LIKE_ESCAPE) | Document.title.like(like, escape=LIKE_ESCAPE))
        .limit(LIMIT)
    ).all()
    hits = []
    for doc in rows:
        if space and (doc.workspace_id or "default") != space:
            continue
        titled = needle.lower() in (doc.title or "").lower()
        score = 0.9 if titled else 0.6
        hits.append(
            {
                "kind": "code", "id": doc.id, "source": "code_files", "title": doc.title or "", "snippet": _line(doc.content, needle),
                "scores": {"bm25": score, "cosine": 0.0, "graph": 0.0}, "score": score,
                "explain": ["matched the name" if titled else "matched the code"], "space": doc.workspace_id or "default",
                "written": "", "flags": [], "category": None,
            }
        )
    return hit_facts.decorate(session, hits)


def _line(body: str | None, needle: str) -> str:
    """The first line holding the characters, trimmed, so the row shows where they are."""
    for line in (body or "").splitlines():
        if needle.lower() in line.lower():
            return line.strip()[:160]
    return ""
