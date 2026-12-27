"""Source text: the client half is read from the scripts and run in node; the page that shows the names is driven by the ui sweeps.

A note is named by its words, never by the picture written before them.

A notice about a note titled `![[harbour.png|360|left]] Harbour walk` read "harbour.png|360|left moved to the bin",
and so did Home, the Library, the timeline and a reminder's own row: each took the heading as it was written.
"""

import json
import re
import shutil
import subprocess

import pytest

from tests._app_js import app_js_text
from tessellate.ai import day_digest, study
from tessellate.api.library_clip import _clip
from tessellate.api.timeline_bands import _clip as timeline_clip
from tessellate.entry import manager_text

SIZED = "![[harbour.png|360|left]]"
LINKED = "![Harbour|360|left](/media/harbour.png)"
NOTES = {
    "the picture first": f"# {SIZED} Harbour walk\n\nCold and bright.",
    "the picture last": f"# Harbour walk {SIZED}\n\nCold and bright.",
    "a Markdown picture": f"# {LINKED} Harbour walk\n\nCold and bright.",
}


@pytest.mark.parametrize("content", NOTES.values(), ids=NOTES)
def test_every_reader_of_a_name_says_the_words_alone(content):
    assert manager_text.extract_title(content) == "Harbour walk"
    assert manager_text.display_title(content) == "Harbour walk"
    assert manager_text.plain_label(content) == "Harbour walk"


def test_the_previews_and_the_quotes_say_no_size():
    content = NOTES["the picture first"]
    said = [manager_text.preview(content), _clip(content), timeline_clip(content), study.note_title(content),
            day_digest._head(content)]
    assert all("Harbour walk" in one for one in said), said
    assert not [one for one in said if "360" in one or "harbour.png" in one or "![" in one], said


def test_a_picture_on_its_own_line_leaves_the_name_to_the_next():
    content = f"{SIZED}\nHarbour walk in the rain"
    assert manager_text.plain_label(content) == "Harbour walk in the rain"
    assert study.note_title(content) == "Harbour walk in the rain"


def test_a_note_that_is_only_a_picture_is_called_by_its_file():
    assert manager_text.plain_label(SIZED) == "harbour.png"
    assert manager_text.extract_title("# ![[harbour.png|360|The harbour]]") == "The harbour"


def test_a_diagram_and_a_link_keep_their_words():
    assert manager_text.preview("[[Harbour walk|the walk]] on Sunday") == "the walk on Sunday"
    assert "Trip map" in _clip("![[Trip map]]")


@pytest.mark.parametrize(("before", "after"), [
    (f"# {SIZED} Harbour walk\nCold.", f"# {SIZED} Pier walk\nCold."),
    (f"# Harbour walk {SIZED}\nCold.", f"# Pier walk {SIZED}\nCold."),
])
def test_a_rename_keeps_the_picture(before, after):
    """The box is filled with the words alone, so saving it must not throw the picture away."""
    assert manager_text.apply_title(before, "Pier walk") == after


@pytest.mark.skipif(shutil.which("node") is None, reason="needs node")
def test_the_browser_says_the_same_name():
    js = app_js_text()
    links = js[js.index("const wikiLinks = {"):]
    links = links[: links.index("\n};") + 3]
    name = re.search(r"function toastName\(.*?\n\}", js, re.S).group(0)
    script = f"""{links}
{name}
console.log(JSON.stringify([toastName({json.dumps(SIZED + " Harbour walk")}), toastName({json.dumps(SIZED)}),
  toastName("my_file_name"), wikiLinks.unpictured("![[Trip map]]")]));"""
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30, check=True).stdout
    #: A note or board put into the text is said by its name, never by its marks.
    assert json.loads(out) == ["“Harbour walk”", "“harbour.png”", "“my_file_name”", "Trip map"]
