"""A note made from the `[[` list or the finder says when private notes were not looked through (L-general-3712).

A dead link's own dialog says it and offers Unlock; these two make the note at once.
"""

from __future__ import annotations

import json
import shutil
import subprocess

import pytest

from tests._app_js import JS_DIR


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
@pytest.mark.parametrize(
    ("open_", "private", "asked", "told"),
    [("false", "true", "false", True), ("false", "true", "true", False), ("true", "true", "false", False), ("false", "false", "false", False)],
)
def test_the_toast_says_private_notes_were_not_searched(open_: str, private: str, asked: str, told: bool):
    source = (JS_DIR / "editor-inline-ai.js").read_text(encoding="utf-8")
    make = source[source.index("offerToCreateWikiTarget.make = ") :]
    make = make[: make.index("\n};\n") + 4]
    unread = next(line for line in source.splitlines() if line.startswith("offerToCreateWikiTarget.unread = "))
    script = f"""
      const said = [], vaultOpen = {open_}, allEntries = [{{ is_private: {private} }}], offerToCreateWikiTarget = {{}};
      const apiJson = async () => ({{ id: 1 }}), refreshEntries = async () => {{}}, pushEntryCreateUndo = () => {{}};
      const voiceLine = (_, text) => text, toast = (text) => said.push(text);
      {unread}
      {make}
      offerToCreateWikiTarget.make("note", "Boiler", {asked}).then(() => console.log(JSON.stringify(said)));"""
    said = json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)
    assert said[0].startswith("Created “Boiler”") and ("not looked through" in said[0]) is told
