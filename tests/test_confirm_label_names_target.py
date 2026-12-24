"""L-chat-508: every Confirm card names what it changes. 34 of 46 confirm
tools said only "Delete category", "Tag note", "Change a setting", so a
model steered by a note's text could swap the target behind a yes."""

from __future__ import annotations

import pytest

from tessellate.ai import tools
from tessellate.ai.tools.tool_focus import needs_confirm
from tessellate.ai.tools.tool_table import TOOLS
from tessellate.entry import manager

#: The body a call writes is shown by the diff, not the label; it is not its target.
_BODIES = {"content", "prompt", "nodes", "history", "steps", "x", "y", "width", "height"}

#: Tools whose target is an optional argument (the schema requires none).
_OPTIONAL_TARGETS = {
    "archive_note": ["note_id"], "pin_note": ["note_id"], "export_note": ["note_id"], "export_notes": ["tag", "category", "topic"],
    "tag_note": ["note_id", "add"], "duplicate_board": ["board"], "rename_board": ["board", "title"],
    "audit_link_reasons": ["limit"], "edit_chats": ["chat", "title"], "edit_contacts": ["contact", "text"], "edit_goals": ["goal", "item"],
    "create_note": ["category"], "set_reminder": ["text", "when"], "link_notes": ["note_id", "other_note_id"],
    "save_skill": ["name", "tools"], "generate_diagram": ["board_id"], "add_map_node": ["text", "board_id"],
}

#: Tools with nothing to name: the whole notebook is their object.
_NO_TARGET = {"check_learned"}


def confirm_tools() -> list[str]:
    return sorted(name for name in TOOLS if needs_confirm(name, {"remove": ["x"]}))


def _sample(name: str) -> tuple[dict, list[str]]:
    """Arguments with a distinct marker per value, and the markers the label must show."""
    spec = TOOLS[name]
    props = spec.parameters.get("properties") or {}
    targets = [k for k in spec.parameters.get("required") or [] if k not in _BODIES] + _OPTIONAL_TARGETS.get(name, [])
    args: dict = {}
    for i, (key, schema) in enumerate(props.items()):
        if schema.get("enum"):
            args[key] = schema["enum"][-1] if key == "action" else schema["enum"][0]
        elif schema.get("type") == "integer":
            args[key] = 7100 + i
        elif schema.get("type") == "array":
            args[key] = [f"Tgt{key}{i}"] if (schema.get("items") or {}).get("type") != "integer" else [7200 + i]
        elif schema.get("type") == "string":
            args[key] = f"Tgt{key}{i}"
    if name == "edit_chats":
        args["action"] = "rename"
    if name == "edit_goals":
        args["action"] = "tick"
    if name == "edit_contacts":
        args["action"] = "log"  # the last action is a nickname since a5ce0ce1a8, checked by name below
    if name == "tag_note":
        args.pop("note_ids", None)
    if name == "archive_note":
        args.pop("note_ids", None)
    if name == "link_notes":
        args.pop("other_note_ids", None)
    if name in ("duplicate_board", "rename_board"):
        args.pop("board_id", None)
    shown = [str(args[k]) if not isinstance(args[k], list) else str(args[k][0]) for k in targets if k in args and not (props.get(k) or {}).get("enum")]
    return args, shown


def test_there_are_confirm_tools_to_check():
    assert len(confirm_tools()) >= 40


def test_every_confirm_label_names_its_target():
    missing = []
    for name in confirm_tools():
        args, shown = _sample(name)
        label = tools.confirm_label(name, args)
        if name in _NO_TARGET:
            words = name.replace("_", " ")
            assert label.lower() != words, name
            continue
        assert shown, f"{name}: no target argument to show"
        lost = [s for s in shown if s not in label]
        if lost:
            missing.append(f"{name}: {label!r} lacks {lost}")
    assert not missing, "\n".join(missing)


@pytest.mark.parametrize("action", ["nickname", "unnickname"])
def test_a_nickname_card_names_the_person_and_the_name(action):
    label = tools.confirm_label("edit_contacts", {"action": action, "contact": "Genevieve", "name": "Gen"})
    assert "Genevieve" in label and "Gen”" in label, label


def test_a_note_target_is_named_by_its_title(session):
    entry = manager.create_entry(session, "# Pancake recipe\n\nFlour and eggs.")
    session.commit()
    with_note = [n for n in confirm_tools() if "note_id" in (TOOLS[n].parameters.get("properties") or {}) and n != "edit_goals"]
    assert len(with_note) >= 8
    for name in with_note:
        args = {"note_id": entry.id, "other_note_id": 1, "add": ["x"], "goal": "g", "action": "link_note"}
        assert "Pancake recipe" in tools.confirm_label(name, args, session), name


def test_the_examples_from_the_audit_read_as_sentences():
    assert tools.confirm_label("delete_category", {"name": "Travel"}) == "Delete the category “Travel”"
    assert tools.confirm_label("set_setting", {"setting": "night_run", "value": "on"}) == "Change the setting “night_run” to “on”"
    assert tools.confirm_label("tag_note", {"note_id": 3, "add": ["urgent"]}) == "Tag note #3: add “urgent”"
    assert tools.confirm_label("merge_categories", {"from": "A", "into": "B"}) == "Merge the category “A” into “B”"


def test_a_planted_long_value_is_cut_to_one_line():
    label = tools.confirm_label("delete_category", {"name": "x" * 500})
    assert len(label) < 100 and label.endswith("…”")
