"""Read indexed rows back by what they are, for a caller that lists a found item
without the table it lives in (Matching records, `api/chat_items.py`)."""

from __future__ import annotations

import json

from sqlalchemy import text
from sqlalchemy.orm import Session


def indexed(session: Session, keys: list[tuple[str, str, int]]) -> dict[tuple[str, str, int], dict]:
    """`{(kind, source, ref_id): {title, body, source, written}}` for each key the
    index holds. By source as well as kind: an image is an attachment's or an
    upload's, a code file a document's or a snippet's, and their ids are their
    own tables'. A binned, private or sealed item is never indexed, so never here."""
    found: dict[tuple[str, str, int], dict] = {}
    for kind, source in {(k, s) for k, s, _ in keys}:
        ids = sorted({i for k, s, i in keys if (k, s) == (kind, source)})
        marks = ", ".join(f":i{n}" for n in range(len(ids)))
        params = {"kind": kind, "source": source, **{f"i{n}": i for n, i in enumerate(ids)}}
        rows = session.execute(
            text(f"SELECT ref_id, source, title, body, written FROM search_rows WHERE kind = :kind AND source = :source AND ref_id IN ({marks})"),  # noqa: S608  # only placeholders are formatted in
            params,
        ).mappings()
        for row in rows:
            found[(kind, source, int(row["ref_id"]))] = dict(row)
    return found


def of_sources(session: Session, sources: tuple[str, ...], ids: list[int]) -> list[dict]:
    """The indexed title and body of these things of one table, whatever kinds they are shown as."""
    listed = {f"s{n}": source for n, source in enumerate(sources)}
    rows = session.execute(
        text(f"SELECT ref_id, title, body FROM search_rows WHERE source IN ({', '.join(':' + key for key in listed)}) AND ref_id IN (SELECT value FROM json_each(:ids))"),  # noqa: S608  # only placeholders are formatted in
        {**listed, "ids": json.dumps(ids)},
    ).mappings()
    return [dict(row) for row in rows]


def newest(session: Session, kinds: list[str], cap: int) -> dict[tuple[str, str, int], dict]:
    """The `cap` newest indexed rows of `kinds`, keyed as `indexed` keys them, newest first."""
    marks = ", ".join(f":k{n}" for n in range(len(kinds)))
    rows = session.execute(
        text(f"SELECT kind, ref_id, source, title, body, written FROM search_rows WHERE kind IN ({marks}) ORDER BY written DESC LIMIT :cap"),  # noqa: S608  # only placeholders are formatted in
        {**{f"k{n}": kind for n, kind in enumerate(kinds)}, "cap": cap},
    ).mappings()
    return {(row["kind"], row["source"], int(row["ref_id"])): {key: row[key] for key in ("title", "body", "source", "written")} for row in rows}


def titles(session: Session, kinds: list[str], cap: int) -> list[tuple[str, str, int, str]]:
    """(kind, source, ref_id, title) of the `cap` newest rows of `kinds` in the space being read."""
    from tessellate.search import engine

    params = {**{f"k{n}": kind for n, kind in enumerate(kinds)}, "cap": cap}
    space = " ".join(engine._space_clause(engine._session_space(session), params))
    marks = ", ".join(f":k{n}" for n in range(len(kinds)))
    rows = session.execute(text(f"SELECT kind, source, ref_id, title FROM search_docs WHERE kind IN ({marks}) {space} ORDER BY written DESC LIMIT :cap"), params)  # noqa: S608  # only placeholders are formatted in
    return [(row[0], row[1], int(row[2]), row[3]) for row in rows]
