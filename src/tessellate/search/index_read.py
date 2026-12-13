"""Read indexed rows back by what they are, for a caller that lists a found item
without the table it lives in (Matching records, `api/chat_items.py`)."""

from __future__ import annotations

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
            text(f"SELECT ref_id, source, title, body, written FROM search_index WHERE kind = :kind AND source = :source AND ref_id IN ({marks})"),  # noqa: S608  # only placeholders are formatted in
            params,
        ).mappings()
        for row in rows:
            found[(kind, source, int(row["ref_id"]))] = dict(row)
    return found


def newest(session: Session, kinds: list[str], cap: int) -> dict[tuple[str, str, int], dict]:
    """The `cap` newest indexed rows of `kinds`, keyed as `indexed` keys them, newest first."""
    marks = ", ".join(f":k{n}" for n in range(len(kinds)))
    rows = session.execute(
        text(f"SELECT kind, ref_id, source, title, body, written FROM search_index WHERE kind IN ({marks}) ORDER BY written DESC LIMIT :cap"),  # noqa: S608  # only placeholders are formatted in
        {**{f"k{n}": kind for n, kind in enumerate(kinds)}, "cap": cap},
    ).mappings()
    return {(row["kind"], row["source"], int(row["ref_id"])): {key: row[key] for key in ("title", "body", "source", "written")} for row in rows}
