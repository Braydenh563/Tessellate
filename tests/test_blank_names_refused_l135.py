"""Source text: the refusals are checked on the request bodies themselves; the source half checks every rename prompt in the frontend asks for a required name, which no route call can see.

A rename to nothing is refused at every PATCH body (L-general-135, audit B1).

Spaces then Enter stored `title: ""` on a recording. Each body below takes its name, trims it, and wants one
character left. A trimmed name is also what is stored, so " Sprint " is kept as "Sprint".
"""
import pytest
from pydantic import ValidationError

from tessellate.api import (
    routes_board_library,
    routes_documents,
    routes_entities,
    routes_files,
    routes_files_exports,
    routes_goals,
    routes_groups,
    routes_properties,
    routes_recordings,
    routes_tags,
)

CASES = [
    (routes_recordings.RecordingPatch, "title"),
    (routes_entities.EntityPatch, "name"),
    (routes_goals.GoalUpdate, "title"),
    (routes_goals.ItemUpdate, "text"),
    (routes_properties.NoteTypePatch, "name"),
    (routes_documents.DocumentPatch, "title"),
    (routes_files.AttachmentRenameBody, "filename"),
    (routes_files_exports.MediaRenameBody, "original_name"),
    (routes_board_library.LibraryItemUpdate, "name"),
    (routes_groups.GroupBody, "name"),
]


@pytest.mark.parametrize(("model", "field"), CASES)
@pytest.mark.parametrize("blank", ["", "   ", "\t \n"])
def test_a_blank_name_is_refused(model, field, blank):
    with pytest.raises(ValidationError):
        model(**{field: blank})


@pytest.mark.parametrize(("model", "field"), CASES)
def test_a_padded_name_is_kept_trimmed(model, field):
    assert getattr(model(**{field: "  Sprint  "}), field) == "Sprint"


def test_the_tag_rename_refuses_a_blank_new_name():
    with pytest.raises(ValidationError):
        routes_tags.RenameBody(old="a", new="  ")


def test_every_rename_prompt_asks_for_a_required_name():
    """Source text: a `promptDialog` whose confirm button says Rename, or whose message starts "Rename", is required."""
    import re
    from pathlib import Path

    js = Path(__file__).resolve().parents[1] / "frontend" / "js"
    missing = []
    for path in sorted(js.glob("*.js")):
        text = path.read_text()
        for match in re.finditer(r"promptDialog\(([^\n]*)", text):
            line = match.group(1)
            renames = 'confirmLabel: "Rename"' in line or re.match(r'["`]Rename\b', line)
            if renames and "required: true" not in line:
                missing.append(f"{path.name}: {line[:70]}")
    assert missing == []
    app = (js / "dialogs.js").read_text()
    assert "if (required && !text) input.setCustomValidity(" in app and '"Type a name first"' in app and "required = false" in app
