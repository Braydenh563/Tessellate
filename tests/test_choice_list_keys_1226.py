"""Source text: the four lists are built by lazy dialogs that need the whole page to run, so which handler they are
wired to is read from the files; the handler itself is run in node. One for the note and document templates and
both diagram pickers (L-general-6364)."""

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"


def test_arrows_choose_enter_takes_and_a_hidden_tile_is_stepped_over():
    if not shutil.which("node"):
        pytest.skip("node is not installed")
    handler = re.search(r"^function choiceListKeys\(.*?^\}", (JS / "editor.js").read_text(encoding="utf-8"), re.M | re.S).group(0)
    script = handler + """
      const tile = (name, shown = true) => ({ name, shown, on: "false", checkVisibility() { return this.shown; }, getAttribute() { return this.on; } });
      const tiles = [tile("a"), tile("b", false), tile("c")];
      const said = [];
      const press = (key) => choiceListKeys(
        { key, currentTarget: { querySelectorAll: () => tiles }, preventDefault: () => said.push("kept") },
        (row) => { tiles.forEach((t) => (t.on = String(t === row))); said.push(row.name); },
        () => said.push("use"));
      for (const key of ["ArrowUp", "ArrowDown", "ArrowDown", "End", "Home", "Enter", "x"]) press(key);
      console.log(JSON.stringify(said));
    """
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True, timeout=30)
    assert [word for word in json.loads(out.stdout) if word != "kept"] == ["c", "a", "c", "c", "a", "use"]
    assert json.loads(out.stdout).count("kept") == 6


def test_no_choice_list_keeps_keys_of_its_own():
    for name in ("documents-templates.js", "note-templates.js", "diagram-suggest.js"):
        source = (JS / name).read_text(encoding="utf-8")
        assert "choiceListKeys(event," in source and "ArrowDown: 1, ArrowRight: 1" not in source, name
