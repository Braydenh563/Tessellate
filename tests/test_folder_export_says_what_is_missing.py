"""Source text: the sentence lives in static markup; nothing runs it.

The Notebook folder row says which of the person's things are not in the folder.

Contacts and goals are counted as left out in the manifest, which nobody reads."""

from __future__ import annotations

from pathlib import Path

from tessellate.entry import folder_files


def test_the_row_names_the_things_a_person_made_that_the_folder_leaves_out():
    left = {kind.table for kind in folder_files.LEFT_OUT}
    html = (Path(__file__).resolve().parents[1] / "frontend/surfaces/settings.html").read_text(encoding="utf-8")
    row = html[html.index("<span>Notebook folder</span>") :][:600]
    assert {"contacts", "goals"} <= left
    assert "Contacts and goals are only in the full backup" in row
