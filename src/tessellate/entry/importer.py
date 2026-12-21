"""Turning an uploaded document into markdown, via markitdown (§37G).

Optional, like `ai/voice.py`'s Whisper: without the package installed, the
route this backs reports "not available" with the install hint rather than
failing in a way that looks broken. `core/extras.py`'s `documents` extra is
what makes it installable from inside the app.
"""

from __future__ import annotations

import importlib.util
import re
from pathlib import Path

from tessellate.core import parse_guard

INSTALL_HINT = (
    "Importing documents needs an add-on that isn't installed yet. Install "
    "“Import documents” in Settings, Packages, then restart the app."
)

#: Splits on a top-level markdown heading, the shape a converted PDF/slide
#: deck comes back in when it has real structure (chapters, one heading per
#: slide). `re.MULTILINE` so `^` matches the start of each line, not just the
#: start of the whole document.
_H1 = re.compile(r"^# .+$", re.MULTILINE)


def markitdown_available() -> bool:
    return importlib.util.find_spec("markitdown") is not None


#: Plain text needs no converter (L-general-613): read as UTF-8 so a .txt, .md
#: or .csv imports with the add-on absent.
PLAIN_SUFFIXES = (".txt", ".md", ".markdown", ".csv")


def can_read(name: str | None) -> bool:
    """Whether a file of this name can be read here: plain text always, anything else with the add-on."""
    return markitdown_available() or is_plain_text(name)


def is_plain_text(name: str | None) -> bool:
    return Path(name or "").suffix.lower() in PLAIN_SUFFIXES


@parse_guard.isolated("document", timeout=180)
def convert_to_markdown(path: Path) -> str:
    """The file's text, as markdown. Raises RuntimeError with the install
    hint when markitdown isn't available, and `parse_guard.ParseStopped`
    when the file hung, crashed or overfilled the reader's child process
    (L-world-class-321)."""
    if path.suffix.lower() in PLAIN_SUFFIXES:
        return path.read_text(encoding="utf-8", errors="replace").strip()
    if not markitdown_available():
        raise RuntimeError(INSTALL_HINT)
    from markitdown import MarkItDown  # imported only when present

    result = MarkItDown().convert(str(path))
    return (result.text_content or "").strip()


def split_into_sections(text: str) -> list[str]:
    """One note per top-level heading, when there is more than one, a slide
    deck or a document with real chapters is more useful as several notes
    than one long one. A single heading, or none, stays as one note: a
    converter that emits "# Page 1", "# Page 2" for a plain letter would
    otherwise turn one page into several near-empty notes.
    """
    text = text.strip()
    if not text:
        return []
    matches = list(_H1.finditer(text))
    if len(matches) < 2:
        return [text]
    sections = [text[: matches[0].start()].strip()]  # anything before the first heading
    for index, match in enumerate(matches):
        end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
        sections.append(text[match.start() : end].strip())
    return [section for section in sections if section]


def read_markdown_upload(file, limit: int) -> tuple[str, str, str]:  # noqa: ANN001  # a Starlette UploadFile
    """(name, text, why it is refused): a file over `limit` bytes, one that is not UTF-8 and one holding a NUL
    (binary; a note's text refuses it, `schemas.not_blank`: L-general-1120) are passed over."""
    raw = file.file.read(limit + 1)
    name = file.filename or "note.md"
    if len(raw) > limit:
        return name, "", "larger than 1 MB"
    #: A UTF-16 file with its BOM (older Windows Notepad's save) is text, not binary (deep audit N-12).
    codec = "utf-16" if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8"
    try:
        text = raw.decode(codec)
    except UnicodeDecodeError:
        return name, "", "not a text file"
    if "\x00" in text:
        return name, "", "not a text file"
    from tessellate.api.schemas import MAX_NOTE_CONTENT  # lazy: api imports this module

    # A note over the cap could be made here but never saved again (422 on every edit; deep audit N-2).
    if len(text) > MAX_NOTE_CONTENT:
        return name, "", f"longer than {MAX_NOTE_CONTENT:,} characters"
    return name, text, ""
