"""What a document, a file or a recording is filed under: tags, a category and properties.

WORLD_CLASS_PLAN decision 65 (L-world-class-392, 393): the selection bars of
the Library's Documents and Media lists do what the Notes bar does, so every
table of `core/filed.py` carries the same three things a note does. Every verb here flushes and
never commits (the route owns the transaction) and answers with `before`, the
state of each changed row, which `restore` takes back for one Undo.
"""

from __future__ import annotations

import json
from collections import Counter

from sqlalchemy import null, select, type_coerce, union_all
from sqlalchemy.orm import Session

from tessellate.core.database import Attachment, Bookmark, Category, Document, MediaUpload, Recording
from tessellate.entry.manager import category_label, get_or_create_category, tags_from_json
from tessellate.entry.tagnames import normalise_tags, renamed
from tessellate.repo import Invalid
from tessellate.repo.bookmarks import clean_tags, tag_list
from tessellate.repo.tags import shut_out

MODELS = {"document": Document, "media": MediaUpload, "attachment": Attachment, "recording": Recording}
#: How many properties one row may hold, and how long a name and a value may be.
MAX_PROPERTIES = 50
MAX_NAME = 60
MAX_VALUE = 300


def _model(kind: str):  # noqa: ANN202
    try:
        return MODELS[kind]
    except KeyError:
        raise Invalid(f"kind must be one of {', '.join(MODELS)}.") from None


def properties_of(row) -> dict[str, str]:  # noqa: ANN001
    try:
        loaded = json.loads(row.properties or "{}")
    except (TypeError, ValueError):
        return {}
    return {str(k): str(v) for k, v in loaded.items()} if isinstance(loaded, dict) else {}


def _category_name(session: Session, row) -> str | None:  # noqa: ANN001
    if row.category_id is None:
        return None
    return session.scalar(select(Category.name).where(Category.id == row.category_id))


def state(session: Session, row) -> dict:  # noqa: ANN001
    """One row as the selection bars read and restore it."""
    return {
        "id": row.id,
        "tags": tags_from_json(row.tags),
        "category": _category_name(session, row),
        "properties": properties_of(row),
    }


def shown(session: Session, rows: list) -> dict[int, dict]:
    """What each row of a list is filed under, by id: the tags, category and properties its card draws and its search box reads."""
    ids = {row.category_id for row in rows if row.category_id is not None}
    names = dict(session.execute(select(Category.id, Category.name).where(Category.id.in_(ids))).all()) if ids else {}
    return {
        row.id: {"tags": tags_from_json(row.tags), "category": names.get(row.category_id) or "", "properties": properties_of(row)}
        for row in rows
    }


def _rows(session: Session, kind: str, ids: list[int]) -> list:
    model = _model(kind)
    return list(session.scalars(select(model).where(model.id.in_(ids)).order_by(model.id)))


def read(session: Session, kind: str, ids: list[int]) -> list[dict]:
    return [state(session, row) for row in _rows(session, kind, ids)]


def _retag(row, add_tags: list[str], gone: set[str]) -> None:  # noqa: ANN001
    kept = [t for t in tags_from_json(row.tags) if t.casefold() not in gone]
    row.tags = json.dumps(normalise_tags([*kept, *add_tags]), ensure_ascii=False)


def _set_property(row, name: str, value: str) -> None:  # noqa: ANN001
    props = properties_of(row)
    if value:
        if name not in props and len(props) >= MAX_PROPERTIES:
            raise Invalid(f"A row holds at most {MAX_PROPERTIES} properties.")
        props[name] = value
    else:
        props.pop(name, None)
    row.properties = json.dumps(props, ensure_ascii=False)


def _property_args(prop_name: str | None, prop_value: str | None) -> tuple[str, str]:
    name = (prop_name or "").strip()[:MAX_NAME]
    if prop_name is not None and not name:
        raise Invalid("A property needs a name.")
    return name, (prop_value or "").strip()[:MAX_VALUE]


def _file_under(session: Session, row, category: str | None) -> None:  # noqa: ANN001
    """The row filed under the name in its own space (from All spaces the default one's was taken), or in none."""
    named = category and category.strip()
    row.category_id = get_or_create_category(session, category_label(category), row.workspace_id).id if named else None


def file_back(session: Session, name: str, ids_by_kind: dict[str, list[int]]) -> int:
    """Documents and files filed under `name` again: the undo of a category that went away. Answers how many."""
    rows = [row for kind, ids in ids_by_kind.items() for row in _rows(session, kind, ids)]
    for row in rows:
        _file_under(session, row, name)
    session.flush()
    return len(rows)


def bulk_edit(
    session: Session,
    kind: str,
    ids: list[int],
    *,
    add: list[str] | None = None,
    remove: list[str] | None = None,
    category: str | None = None,
    clear_category: bool = False,
    prop_name: str | None = None,
    prop_value: str | None = None,
) -> list[dict]:
    """Tags added and taken off, a category set or cleared, one property set or
    (with no value) removed, on every chosen row. Answers each row's state
    from before, for `restore`."""
    rows = [row for row in _rows(session, kind, ids) if not shut_out(session, row)]
    before = [state(session, row) for row in rows]
    add_tags = normalise_tags(add or [])
    gone = {t.casefold() for t in normalise_tags(remove or [], split=False)}
    name, value = _property_args(prop_name, prop_value)
    files = bool(category and category.strip()) or clear_category
    for row in rows:
        if add_tags or gone:
            _retag(row, add_tags, gone)
        if files:
            _file_under(session, row, category)
        if name:
            _set_property(row, name, value)
    session.flush()
    return before


def restore(session: Session, kind: str, items: list[dict]) -> list[dict]:
    """Put rows back to the given states: the Undo of `bulk_edit`."""
    by_id = {row.id: row for row in _rows(session, kind, [int(i["id"]) for i in items]) if not shut_out(session, row)}
    before = [state(session, row) for row in by_id.values()]
    for item in items:
        row = by_id.get(int(item["id"]))
        if row is None:
            continue
        row.tags = json.dumps(normalise_tags(item.get("tags") or []), ensure_ascii=False)
        _file_under(session, row, item.get("category"))
        props = {str(k)[:MAX_NAME]: str(v)[:MAX_VALUE] for k, v in list((item.get("properties") or {}).items())[:MAX_PROPERTIES]}
        row.properties = json.dumps(props, ensure_ascii=False)
    session.flush()
    return before


def _tag_rows(session: Session, kind: str) -> list:
    model = Bookmark if kind == "bookmark" else _model(kind)
    return list(session.scalars(select(model).where(model.tags.not_in(("", "[]")))))


def _tags(row) -> list[str]:  # noqa: ANN001
    return tag_list(row.tags) if isinstance(row, Bookmark) else tags_from_json(row.tags)


def tag_counts(session: Session) -> dict[str, int]:
    """How many documents, files, recordings and bookmarks carry each tag."""
    return dict(Counter(tag for tags in tag_lists(session) for tag in set(tags)))


def tag_lists(session: Session) -> list[list[str]]:
    """The tags of each document, file, recording and bookmark that has any, in one read of that column alone: a
    document's whole text used to be read to count its tags. A bookmark's are written another way (`tag_list`), so
    they have a column of their own, which also opens them with their own type."""
    filed = [select(model.tags.label("filed"), type_coerce(null(), Bookmark.tags.type).label("marked")).where(model.tags.not_in(("", "[]"))) for model in MODELS.values()]
    marked = select(type_coerce(null(), Document.tags.type).label("filed"), Bookmark.tags.label("marked")).where(Bookmark.tags.not_in(("", "[]")))
    # Each part is a subquery, so the space and bin rules on its table still reach it.
    rows = session.execute(union_all(*(part.subquery().select() for part in (*filed, marked))))
    return [tags for held, marks in rows if (tags := tag_list(marks) if held is None else tags_from_json(held))]


def _write_tags(row, tags: list[str]) -> None:  # noqa: ANN001
    row.tags = clean_tags(tags) if isinstance(row, Bookmark) else json.dumps(normalise_tags(tags, split=False), ensure_ascii=False)


def _put_away(row) -> bool:  # noqa: ANN001
    """In the bin or private: Chat changes neither."""
    return bool(getattr(row, "is_deleted", False) or getattr(row, "is_private", False))


def open_holders(session: Session, name: str) -> dict[str, list[int]]:
    """By kind, the documents, files and bookmarks with the tag that Chat may change."""
    found = {kind: [row.id for row in _tag_rows(session, kind) if name in _tags(row) and not _put_away(row)] for kind in (*MODELS, "bookmark")}
    return {kind: ids for kind, ids in found.items() if ids}


def reorder(session: Session, order: dict) -> None:
    """Each row's tags as `order` ({kind: {id: tags}}) had them, any it never had after; never commits."""
    for kind, rows in order.items():
        if kind not in (*MODELS, "bookmark"):
            continue
        model = Bookmark if kind == "bookmark" else _model(kind)
        wanted = {int(i): list(tags) for i, tags in rows.items()}
        for row in session.scalars(select(model).where(model.id.in_(wanted))):
            at = {t: i for i, t in enumerate(wanted[row.id])}
            if not shut_out(session, row):
                _write_tags(row, sorted(_tags(row), key=lambda t: at.get(t, len(at))))
    session.flush()


def retag_everywhere(
    session: Session, olds: list[str], new: str = "", only: dict[str, list[int]] | None = None
) -> dict[str, dict[int, list[str]]]:
    """`repo/tags.py`'s rename and remove (`new` empty) on the documents, files and bookmarks: a tag is one name
    wherever it is, and it used to stay behind on these. The names match as they do there, letter for letter, and a nested
    tag goes with the one it is under; `only` keeps to the rows it names. Answers each changed row's tags from before, by kind."""
    held: dict[str, dict[int, list[str]]] = {}
    for kind in (*MODELS, "bookmark"):
        for row in _tag_rows(session, kind):
            if shut_out(session, row):
                continue
            tags = _tags(row)
            left = renamed(tags, olds, new) if new else [t for t in tags if t not in olds]
            if left != tags and (only is None or row.id in only.get(kind, ())):
                held.setdefault(kind, {})[row.id] = tags
                _write_tags(row, left)
    session.flush()
    return held


def add_tag(session: Session, name: str, ids_by_kind: dict[str, list[int]]) -> int:
    """The tag put on the named documents, files and bookmarks. Answers how many of them there are."""
    count = 0
    for kind, ids in ids_by_kind.items():
        model = Bookmark if kind == "bookmark" else _model(kind)
        for row in session.scalars(select(model).where(model.id.in_(ids))):
            if shut_out(session, row):
                continue
            _write_tags(row, [*(t for t in _tags(row) if t != name), name])
            count += 1
    session.flush()
    return count


def restore_tags(session: Session, held: dict[str, dict[int, list[str]]]) -> None:
    """The undo of `retag_everywhere`; a row gone since is passed over."""
    for kind, rows in held.items():
        model = Bookmark if kind == "bookmark" else _model(kind)
        for row in session.scalars(select(model).where(model.id.in_(rows))):
            if shut_out(session, row):
                continue
            _write_tags(row, rows[row.id])
    session.flush()
