"""Every input has a bound at the model (audit 1029 H10, X26, N18, G27).

One place for the limits a request body or upload is held to, so a new field
reaches for a name here instead of choosing its own number (or none).
"""

from __future__ import annotations

import re
from typing import Annotated

from fastapi import HTTPException, Query
from pydantic import BaseModel, BeforeValidator, Field, StringConstraints, field_validator
from starlette.formparsers import MultiPartParser

class NulFree(BaseModel):
    """A body whose `title` and `content` hold no NUL: one stored there truncates exports and search at that
    byte (audit 2026-12-21)."""

    @field_validator("title", "content", check_fields=False)
    @classmethod
    def _no_nul(cls, value):
        if isinstance(value, str) and "\x00" in value:
            raise ValueError("a NUL character cannot be stored; remove it")
        return value


#: A stored display name (an attachment, a media upload): long enough for any
#: real filename, short enough to be a readable row and an aria-label.
NAME_MAX = 120


def name_of(max_length: int):
    """A name that is trimmed and not blank (L-general-135): spaces then Enter in a Rename box stored
    `title: ""` on a recording. `min_length` alone passes "   ", so the strip comes first."""
    return Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=max_length)]

#: The words of a search box. More than this is a pasted passage: its start is what is looked for. Refused, the box
#: said that nothing matches (the Library's cold try, 2026-12-23).
SEARCH_WORDS_MAX = 200
#: The `Query()` is in the type and a route gives a bare default: beside `= Query("")` FastAPI drops the validator, and
#: the bound held on no route.
SearchWords = Annotated[str, Query(), BeforeValidator(lambda words: words[:SEARCH_WORDS_MAX] if isinstance(words, str) else words)]

#: Prior chat turns a request may carry. The page sends at most five
#: (`MAX_CLIENT_HISTORY`, capture-ask.js); the server clips again to fit the
#: model, so this only stops a body that is a payload rather than a history.
HISTORY_MAX_TURNS = 40
#: One side of one turn. An answer can be long; 600 MB of them cannot be a chat.
TURN_TEXT_MAX = 50_000

#: Steps in one batch undo (a change to several notes or board items).
BATCH_STEPS_MAX = 200
#: The edited text of an attached file, in characters: the upload cap
#: (`MAX_FILE_BYTES`, 50 MB) is the most a file can hold, so the same figure.
FILE_TEXT_MAX = 50 * 1024 * 1024
#: The same file as base64 (4 characters for every 3 bytes) for the save route.
FILE_BASE64_MAX = FILE_TEXT_MAX * 4 // 3 + 4
#: The form parser spills an upload over 1 MB to the system's temp folder, plain, before any route sees it: a
#: private note's picture was on disk unsealed for the length of the request (L-general-3340). It stays in
#: memory up to the upload cap; a larger one (a restored backup) still spills.
MultiPartParser.spool_max_size = FILE_TEXT_MAX + 1
#: A persona, response mode, tool or skill-input name or value.
LABEL_MAX = 80

#: A graph position. The map is a few thousand units across; a pin outside
#: this range is not a place, and 1e308 breaks the camera fit.
PIN_LIMIT = 1_000_000.0
PinCoord = Annotated[float, Field(ge=-PIN_LIMIT, le=PIN_LIMIT, allow_inf_nan=False)]

#: A run of blanks longer than any sentence needs. A question of 20,000 spaces
#: is a payload, and the readers that scan for a word after "any blanks" would
#: walk all of it (second eye 1030 F14), so a longer run is cut to one blank
#: (or one line break when the run holds one) before any reader sees it.
BLANK_RUN_MAX = 40
_BLANK_RUN = re.compile(rf"\s{{{BLANK_RUN_MAX},}}")
#: The same for marks, at a length no table rule or divider reaches: "so" and 19,000 commas held the chat route for 30 seconds (L-general-3834).
MARK_RUN_MAX = 200
_MARK_RUN = re.compile(rf"[\W_]{{{MARK_RUN_MAX},}}")


def squeeze_blanks(text: str) -> str:
    """`text` with every run of `BLANK_RUN_MAX` or more blanks made one, and every run of `MARK_RUN_MAX`
    or more marks (blanks among them) cut to its first `MARK_RUN_MAX`."""
    text = _BLANK_RUN.sub(lambda run: "\n" if "\n" in run.group() else " ", text)
    return _MARK_RUN.sub(_cut, text)


def _cut(run: re.Match[str]) -> str:
    marks = run.group()
    kept = marks[:MARK_RUN_MAX]
    if any(m.isspace() for m in marks) and not kept[-1].isspace():
        kept += "\n" if "\n" in marks else " "  # the words on each side stay apart
    return kept


def display_name(raw: str | None, fallback: str) -> str:
    """The name to keep for an upload: no folders, no control characters, at
    most `NAME_MAX` characters with the extension kept."""
    name = (raw or "").replace("\\", "/").rsplit("/", 1)[-1]
    name = "".join(ch for ch in name if ch.isprintable()).strip()
    if not name or name in {".", ".."}:
        return fallback[:NAME_MAX]
    if len(name) <= NAME_MAX:
        return name
    stem, dot, suffix = name.rpartition(".")
    if not dot or len(suffix) > 12:
        return name[:NAME_MAX]
    return stem[: NAME_MAX - len(suffix) - 1] + "." + suffix


#: The first bytes each picture type opens with. Text named `.png` was kept
#: and served as `image/png` (audit 1030 Y15): safe behind `nosniff` and the
#: CSP, but not a picture.
_OPENS_WITH = {
    ".png": (b"\x89PNG\r\n\x1a\n",),
    ".jpg": (b"\xff\xd8\xff",),
    ".jpeg": (b"\xff\xd8\xff",),
    ".gif": (b"GIF87a", b"GIF89a"),
    ".bmp": (b"BM",),
    ".ico": (b"\x00\x00\x01\x00",),
}


def _is_its_type(head: bytes, suffix: str) -> bool:
    if suffix == ".webp":
        return head[:4] == b"RIFF" and head[8:12] == b"WEBP"
    if suffix == ".avif":
        return head[4:8] == b"ftyp"
    if suffix == ".pdf":
        return b"%PDF-" in head
    if suffix == ".mp4":
        return head[4:8] == b"ftyp"
    if suffix == ".webm":
        return head.startswith(b"\x1a\x45\xdf\xa3")
    opens = _OPENS_WITH.get(suffix)
    return opens is None or head.startswith(opens)


def check_image_upload(head: bytes, size: int, suffix: str = "") -> None:
    """Refuse an empty upload, markup named like a picture, and a file that
    does not open the way its type does."""
    if size <= 0:
        raise HTTPException(status_code=422, detail="That file is empty.")
    if head.lstrip()[:1] == b"<" or not _is_its_type(head, suffix):
        what = "a video" if suffix in (".mp4", ".webm") else "an image or PDF"
        raise HTTPException(status_code=415, detail=f"That file is not {what}.")


def id_list(ids: str, cap: int) -> list[int]:
    """The ids in "3, 4,x,5", in their order, once each, up to `cap`; an id past SQLite's range names nothing."""
    parts = (part.strip() for part in ids.split(","))
    return list(dict.fromkeys(int(part) for part in parts if part.isascii() and part.isdigit() and len(part) <= 18))[:cap]
