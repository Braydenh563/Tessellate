"""The one shape of a chat turn's meta event, for /chat/stream and the blocking POST /chat alike."""

from __future__ import annotations

#: The one meta shape (L-chat-311): every meta event the stream sends starts from it, and the blocking
#: POST /chat reads the same keys into `ChatResponse`. The composed and web metas once sent
#: `when_phrase: None` where the response reads a string: the stream drew it, the blocking route gave 500.
META_SHAPE: dict = {
    "raw_results": [], "picture_alts": {}, "picture_sizes": {}, "search_mode": "keyword", "connected_ids": [],
    "match_info": {}, "when_phrase": "", "as_of": None, "as_of_revisions": {}, "answered_by": None,
    "ollama_running": False, "composed": False,
}
_META_TYPES = {"raw_results": list, "picture_alts": dict, "picture_sizes": dict, "search_mode": str, "connected_ids": list,
               "match_info": dict, "when_phrase": str, "as_of_revisions": dict, "ollama_running": bool, "composed": bool}


def lean_row(row: dict) -> dict:
    """A note row without its empty fields (L-general-513). `raw_results` rows are `EntryOut` dumps whose
    null, false, "" and {} fields (about 40 of 55) were 62 KB on a long answer; every frontend reader tests
    them for truthiness, so a missing key reads the same. Lists and numbers stay: readers take `.length`.
    `content` stays too: `EntryOut` requires it, and a found contact's row has none, so POST /chat answered 422."""
    return {k: v for k, v in row.items() if k == "content" or v is not None and v is not False and v != "" and v != {}}


def check_meta(meta: dict) -> dict:
    """`meta` unchanged, or ValueError naming each field of the wrong type."""
    wrong = sorted(k for k, kind in _META_TYPES.items() if k in meta and not isinstance(meta[k], kind))
    if wrong:
        raise ValueError(f"chat meta fields of the wrong type: {wrong}")
    return meta


def meta_event(**fields: object) -> dict:
    """A meta event in the one shape, checked; no when phrase is "", never None."""
    base = {k: (type(v)() if isinstance(v, (list, dict)) else v) for k, v in META_SHAPE.items()}
    return check_meta({"type": "meta", **base, **fields, "when_phrase": fields.get("when_phrase") or ""})
