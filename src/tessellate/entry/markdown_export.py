"""The notes as a zip of Markdown files: what Export writes, from the app, the command line or an act.
"""

from __future__ import annotations
import io
import zipfile
from sqlalchemy.orm import Session
from tessellate.entry import folder_files, manager, note_file, vault_export
from tessellate.entry.export_rows import export_rows


def build_markdown_export(session: Session, ids: list[int] | None = None, leave_private: bool = False) -> bytes:
    """The zip itself, as bytes, with nothing HTTP about it.

    Lifted out of the route below so `python -m tessellate --export PATH`
    writes exactly the same archive the Settings button downloads, rather
    than a second implementation that drifts. uninstall.sh and
    uninstall.bat call that entry point for `--export`, which is the whole
    point: someone removing the app should be able to take their notes out
    first, from a terminal, with no browser and no running server.

    The audit line is written here rather than in the route so a CLI export
    is recorded too: "where did this zip come from" is the same question
    either way.
    """
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        write_markdown_notes(session, ids, archive, leave_private=leave_private, files=True)
    return buffer.getvalue()


def write_markdown_notes(session: Session, ids: list[int] | None, archive: zipfile.ZipFile, prefix: str = "", leave_private: bool = False, files: bool = False) -> None:
    """The export's .md files written into `archive` under `prefix`, and its
    audit line. The board folder writes them straight into its spool (review
    of #222): it used to build this zip in memory and copy it note by note."""
    _categories, entries, _links = export_rows(session, ("note",), leave_private)  # not a board's stub, an empty note (L-general-660)
    #: A selection (WORLD_CLASS_PLAN 5 item 6, section 8 row 30): the same
    #: files the whole export writes, for these notes only.
    if ids is not None:
        wanted = set(ids)
        entries = [entry for entry in entries if entry.id in wanted]
    taken: set[str] = set()
    names = manager.bulk_category_names(session, entries)
    named = vault_export.Files(session, [
        vault_export.note_row(entry, vault_export.BIN_FOLDER if entry.is_deleted else vault_export.folder_path(names.get(entry.category_id, manager.UNCATEGORISED)))
        for entry in entries])
    for entry, _category, _words, text in note_file.markdown_files(session, entries):
        base = named.base["note", entry.id]
        text = vault_export.linked(text, named.named)
        if files:
            text = folder_files.take_note_files(session, entry, text, archive, taken, base)
        archive.writestr(f"{prefix}{base}.md", text)
    detail = "markdown" if ids is None else f"markdown, {len(entries)} selected"
    manager.log_action(session, "exported", "data", detail=detail)
    session.commit()
