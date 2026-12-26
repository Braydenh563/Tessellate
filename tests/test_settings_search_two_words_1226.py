"""Source text: `settingVocab.joined` is lifted from settings-find.js and run in node; the rows are read from the page.

"back up" found "Load the search model when the app starts", and "font bigger" the "Bigger machines" row.
"""

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

FRONTEND = Path(__file__).resolve().parents[1] / "frontend"


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_a_word_typed_as_two_is_read_as_the_one_the_settings_say():
    text = (FRONTEND / "js/settings-find.js").read_text(encoding="utf-8")
    joined = re.search(r"^  settingVocab\.joined = .*?^  \};", text, re.S | re.M)
    assert joined
    script = f"""
const settingVocab = {{}};
{joined.group(0)}
const vocab = new Set(["backups", "password", "text", "size", "shortcut"]);
const asked = ["back up", "Change pass word", "short cut", "text size", "password", "", "back"];
process.stdout.write(JSON.stringify(asked.map((q) => settingVocab.joined(q, vocab))));
"""
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout
    assert json.loads(out) == ["backup", "Change password", "shortcut", "text size", "password", "", "back"]


def test_text_size_is_found_by_the_words_people_use_for_it():
    page = (FRONTEND / "surfaces/settings.html").read_text(encoding="utf-8")
    words = re.search(r'data-synonyms="([^"]*)"><span>Text size', page)
    assert words and {"fonts", "bigger", "smaller"} <= set(words.group(1).split())
