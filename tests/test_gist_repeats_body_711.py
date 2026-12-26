"""Source text: the function is lifted from the script and run in node, since the card is built in the browser.

L-chat-711: a card's gist is not drawn when it repeats the body's opening.

`gistRepeatsOpening` compared the gist with the note's raw text, title line
included, so a titled note ("# Gym plan", then the text) showed its first
sentence twice: once as the gist, cut with an ellipsis, and once as the body,
which the card draws without the title line.
"""

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

TABS = (Path(__file__).resolve().parents[1] / "frontend/js/note-cards-late.js").read_text(encoding="utf-8")
SENTENCE = "I went to the gym on Monday and did legs, then on Wednesday I did a long push session with bench"

pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")


def _repeats(gist: str, content: str) -> bool:
    fn = re.search(r"^function gistRepeatsOpening\(.*?^\}", TABS, re.S | re.M)
    assert fn
    script = f"""
const stripMarkdownPreview = (t) => String(t).replace(/[#*_`>]/g, "");
const stripFrontmatter = (t) => String(t).replace(/^---\\n[\\s\\S]*?\\n---\\n/, "");
{fn.group(0)}
process.stdout.write(JSON.stringify(gistRepeatsOpening({json.dumps(gist)}, {json.dumps(content)})));
"""
    return json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)


@pytest.mark.parametrize(
    "content",
    [
        f"{SENTENCE} and overhead press. More follows.",
        f"# Gym plan\n\n{SENTENCE} and overhead press. More follows.",
        f"Gym plan\n{SENTENCE} and overhead press. More follows.",
        f"---\ntags: [gym]\n---\n# Gym plan\n\n{SENTENCE} and overhead press.",
    ],
    ids=["no title", "heading title", "plain title", "frontmatter and title"],
)
def test_a_gist_cut_from_the_bodys_first_sentence_is_dropped(content):
    assert _repeats("I went to the gym on Monday and did legs, then on Wednesday I did a long push session…", content)


def test_a_gist_that_says_something_else_is_kept():
    assert not _repeats("Three sessions a week, legs first.", f"# Gym plan\n\n{SENTENCE}.")
    assert not _repeats("", f"# Gym plan\n\n{SENTENCE}.")


def test_a_gist_never_joins_two_lines_with_a_list_between_them():
    from tessellate.ai import composer_gist

    steps = "\n".join(f"{i}. Fold the dough and leave it for {i}0 minutes in the warm" for i in range(1, 8))
    line = composer_gist.gist(f"# Slow focaccia\n\nServes 4\n\n{steps}\n\nWet your hands first.")
    assert line == "Wet your hands first."
