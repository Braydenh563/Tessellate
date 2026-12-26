"""Source text: the edit runs under node, the rest is wiring and copy, and the drawn result is measured in the app. L-documents-260: paragraph alignment saved as `<p align="x">` wrappers, and Video in Insert.

The edit is a pure function (the docAlign block of documents-md-actions.js, `docAlign.edit`), run here under node; the wiring (commands, toolbar,
Read and Live drawing, Insert row, Guide) is pinned as source text, and the drawn result is measured in the app."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest
from tests._app_js import lazy_modules_source

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "frontend" / "js"
NODE = shutil.which("node")

DRIVER = """
const fs = require("fs");
global.window = global;
const src = fs.readFileSync(process.argv[2], "utf8");
eval(src.split("// docAlign:begin")[1].split("// docAlign:end")[0]);
const cases = JSON.parse(process.argv[3]);
console.log(JSON.stringify(cases.map(([v, a, b, m]) => window.docAlign.edit(v, a, b, m))));
"""


def edits(*cases: tuple[str, int, int, str]) -> list[dict | None]:
    out = subprocess.run(
        [NODE, "-e", DRIVER, "x", str(JS / "documents-md-actions.js"), json.dumps(cases)], capture_output=True, text=True, check=True
    ).stdout
    return json.loads(out)


needs_node = pytest.mark.skipif(NODE is None, reason="node is not installed")


@needs_node
def test_centre_wraps_the_paragraph_and_left_takes_it_off() -> None:
    [wrapped] = edits(("Intro\n\nHello world\nsecond line\n\nEnd", 8, 8, "center"))
    assert wrapped["value"] == 'Intro\n\n<p align="center">Hello world\nsecond line</p>\n\nEnd'
    [plain] = edits((wrapped["value"], 10, 10, "left"))
    assert plain["value"] == "Intro\n\nHello world\nsecond line\n\nEnd"


@needs_node
def test_a_second_choice_changes_the_wrapper_and_never_nests() -> None:
    [right] = edits(('<p align="center">Word</p>', 5, 5, "right"))
    assert right["value"] == '<p align="right">Word</p>'
    [again] = edits((right["value"], 0, 0, "right"))
    assert again["value"].count("<p ") == 1


@needs_node
def test_every_paragraph_the_selection_touches_changes_and_the_rest_do_not() -> None:
    text = "# Title\n\nOne\n\nTwo\n\nThree"
    [done] = edits((text, text.index("One"), text.index("Two") + 1, "justify"))
    assert done["value"] == '# Title\n\n<p align="justify">One</p>\n\n<p align="justify">Two</p>\n\nThree'


@needs_node
@pytest.mark.parametrize(
    "block",
    ["## Heading", "- item", "1. item", "> quote", "| a | b |\n| - | - |", "```\ncode\n```", "    indented code", "---", "$$\nx\n$$", ":::columns", "[TOC]"],
)
def test_headings_lists_tables_and_code_are_left_alone(block: str) -> None:
    [result] = edits((block, 0, len(block), "center"))
    assert result is None


@needs_node
def test_a_line_inside_a_fence_or_front_matter_is_left_alone() -> None:
    fenced = "```\nplain words\n```"
    [inside] = edits((fenced, fenced.index("plain"), fenced.index("plain"), "center"))
    assert inside is None
    front = "---\ntitle: x\n---\n\nBody"
    [props] = edits((front, front.index("title"), front.index("title"), "center"))
    assert props is None
    [body] = edits((front, len(front), len(front), "center"))
    assert body["value"].endswith('<p align="center">Body</p>')


@needs_node
def test_a_hand_written_value_outside_the_four_is_not_a_wrapper() -> None:
    [done] = edits(('<p align="evil">Word</p>', 0, 0, "center"))
    assert done["value"].count("<p ") == 2  # kept as text, wrapped, never reinterpreted


def test_commands_are_in_the_palette_and_the_bar() -> None:
    commands = (JS / "documents-commands.js").read_text(encoding="utf-8")
    for mode, label in (("left", "Align left"), ("center", "Align centre"), ("right", "Align right"), ("justify", "Justify")):
        assert f'id: "align-{mode}"' in commands and f'label: "{label}"' in commands
        assert f'applyMarkdown("align-{mode}")' in commands
    actions = (JS / "documents-md-actions.js").read_text(encoding="utf-8")
    assert 'custom: "align"' in actions and 'custom: "video"' in actions
    html = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    for mode in ("left", "center", "right", "justify"):
        assert f'data-md="align-{mode}"' in html
    assert 'id="doc-toolbar-align"' in html


def test_no_chord_is_claimed_that_the_app_already_owns() -> None:
    commands = (JS / "documents-commands.js").read_text(encoding="utf-8")
    block = re.findall(r'\{ id: "align-\w+".*?keys: "([^"]*)"', commands)
    assert block == ["none"] * 4  # Ctrl+Shift+L, E and R are the theme, selection actions and recording; J is the browser's console


def test_the_four_values_are_the_only_ones_read_and_drawn() -> None:
    reader = (JS / "navigation-tabs.js").read_text(encoding="utf-8")
    assert "(left|center|right|justify)" in reader
    live = (JS / "documents-md-actions.js").read_text(encoding="utf-8")
    assert live.count("(left|center|right|justify)") >= 2
    css = (ROOT / "frontend" / "css" / "09-editor.css").read_text(encoding="utf-8")
    for mode in ("left", "center", "right", "justify"):
        assert f'#doc-preview p[align="{mode}"]' in css
    theme = (JS / "documents-cm-theme-rules.js").read_text(encoding="utf-8")
    assert ".cm-md-align-center" in theme and ".cm-md-align-justify" in theme
    assert "docAlign" in (JS / "documents-cm.js").read_text(encoding="utf-8")


def test_video_is_an_insert_row_that_saves_a_plain_link_and_read_draws_a_player() -> None:
    editor = (JS / "editor.js").read_text(encoding="utf-8")
    assert 'id: "video"' in editor and 'editorApplyNamed(t, "video")' in editor
    actions = (JS / "documents-md-actions.js").read_text(encoding="utf-8")
    assert "docImagePick(box, boxId, action.custom === \"video\")" in actions and '"video/mp4,video/webm,.mp4,.webm"' in actions
    reader = (JS / "navigation-tabs.js").read_text(encoding="utf-8")
    assert "imageLayout?.isVideo" in reader and "imageLayout.video" in reader


def test_the_code_rides_in_a_file_the_documents_bundle_already_loads() -> None:
    assert '"/js/documents-md-actions.js"' in lazy_modules_source()
    assert "window.docAlign = " in (JS / "documents-md-actions.js").read_text(encoding="utf-8")


def test_the_guide_names_each_control() -> None:
    from tessellate.ai.help_topics_core import HELP_TOPICS

    body = str(next(t["body"] for t in HELP_TOPICS if t["id"] == "documents-align"))
    for said in ("Align left", "Align centre", "Align right", "Justify", '<p align="center">', "Video", "plays in Read view"):
        assert said in body, said
