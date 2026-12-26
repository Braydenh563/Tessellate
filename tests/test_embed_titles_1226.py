"""Source text: the client's own naming functions are cut from the shipped scripts and run under node, to compare them with the server's.

A note that is only an embed is named by what it embeds, never by the raw mark (LEDGER L-ui-modernisation-9200)."""

import json
import re
import shutil
import subprocess

import pytest

from tessellate.api.library_clip import title_and_preview
from tessellate.entry import manager_text
from tessellate.search.plain_line import plain_line
from tests._app_js import app_js_text
from tests._live_server import run_node

EMBEDS = {
    "![[Allotment]]": "Allotment",
    "![[Allotment#^ab12]]": "Allotment",
    "![[board:12|House jobs]]": "House jobs",
    "![[Allotment|360]]": "Allotment",
    "# ![[Allotment]]": "Allotment",
}


@pytest.mark.parametrize(("content", "name"), EMBEDS.items())
def test_every_reader_of_a_name_says_what_is_embedded(content, name):
    assert manager_text.display_title(content) == name
    assert manager_text.plain_label(content) == name
    assert title_and_preview(content) == (name, "")
    assert plain_line(content) == name


def test_words_under_the_embed_stay_the_preview_and_a_picture_keeps_its_file():
    name, rest = title_and_preview("![[Allotment]]\n\nwords after")
    assert (name, rest.strip()) == ("Allotment", "words after")
    assert manager_text.plain_label("![[harbour.png|360|left]]") == "harbour.png"


def test_the_client_names_it_the_same_way():
    if not shutil.which("node"):
        pytest.skip("needs node")
    source = re.search(r"^const wikiLinks = \{.*?^\};", app_js_text(), re.M | re.S).group(0)
    script = f"{source}\nconsole.log(JSON.stringify({json.dumps([*EMBEDS, '![[harbour.png|360|left]]'])}.map(wikiLinks.words)));"
    done = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=60)
    assert done.returncode == 0, done.stderr
    assert [said.removeprefix("# ") for said in json.loads(done.stdout)] == [*EMBEDS.values(), "harbour.png"]


def test_the_note_list_and_the_timeline_name_it(tmp_path):
    out = run_node(tmp_path, "_embed_titles_live.js")
    assert out["list"] == ["Allotment", "House jobs", "Allotment"], out
    assert out["timeline"] == ["Allotment", "House jobs"], out
