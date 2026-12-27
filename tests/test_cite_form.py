"""Source text: only the pure half is cut out and run in node, the form needs the app. The source form (`documents-cite-form.js`): what people type for a name, a day and a source becomes the line kept.

The pure half runs in node; the form itself is tried in the app.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"
pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")


def _js(expr: str):
    form = (JS / "documents-cite-form.js").read_text(encoding="utf-8")
    region = form[form.index("// CITE-FORM-BEGIN") : form.index("// CITE-FORM-END")]
    engine = (JS / "cite-engine.js").read_text(encoding="utf-8")
    script = f"const window = {{}};\n{engine}\nconst Engine = window.CiteEngine;\n{region}\nconsole.log(JSON.stringify({expr}));"
    out = subprocess.run(["node", "-"], input=script, capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr[-600:]
    return json.loads(out.stdout)


@pytest.mark.parametrize(
    ("typed", "names"),
    [
        ("Lee, Kim; Ito, Ren", ["Lee, Kim", "Ito, Ren"]),
        ("Kim Lee and Ren Ito", ["Lee, Kim", "Ito, Ren"]),
        ("Kim Lee, Ren Ito, Ji Park", ["Lee, Kim", "Ito, Ren", "Park, Ji"]),
        ("Kim Lee, Ren Ito, & Ji Park", ["Lee, Kim", "Ito, Ren", "Park, Ji"]),
        ("Matthew P. Walker", ["Walker, Matthew P."]),
        ("Rineke van der Berg", ["van der Berg, Rineke"]),
        ("World Health Organization", ["World Health Organization"]),
        ("Rolling Stone,", ["Rolling Stone"]),
        ("Plato", ["Plato"]),
        ("", []),
    ],
)
def test_names_are_read_in_the_ways_people_write_them(typed: str, names: list[str]) -> None:
    assert _js(f"namesIn({json.dumps(typed)})") == names


@pytest.mark.parametrize(
    ("typed", "day"),
    [("2020", "2020"), ("2020-03-04", "2020-03-04"), ("4 March 2020", "2020-03-04"), ("March 2020", "2020-03"), ("n.d.", ""), ("", ""), ("soon", None), ("2020-19", None)],
)
def test_a_day_is_read_as_typed_or_refused(typed: str, day: str | None) -> None:
    assert _js(f"dateIn({json.dumps(typed)})") == day


def test_a_kept_clip_fills_in_what_its_page_said() -> None:
    props = {"source": "https://ex.org/a", "site": "Example", "author": "Kim Lee", "published": "2020-03-04"}
    got = _js(f"factsOf('[[Short naps]]', {json.dumps(props)})")
    assert got["title"] == "Short naps" and got["authors"] == ["Lee, Kim"] and got["date"] == "2020-03-04"
    assert got["where"] == "Example" and got["url"] == "https://ex.org/a" and got["kept"] == "[[Short naps]]"


def test_a_thing_nobody_filled_in_is_cited_in_its_own_words() -> None:
    assert _js("[factsOf('[[Trains]]'), factsOf('https://ex.org/a'), factsOf('[A page](https://ex.org/a)')].map(told)") == [False, False, True]


def test_a_written_source_opens_as_it_was_saved() -> None:
    line = 'Lee, Kim (2020). "Naps". In Sleep, 12(3), 44-59. <https://ex.org/a>.'
    assert _js(f"Engine.write(factsOf({json.dumps(line)}))") == line
    assert _js(f"keyFor(factsOf({json.dumps(line)}))") == "Lee 2020"


@pytest.mark.parametrize(
    ("text", "at", "style", "made"),
    [
        ("Naps help.", 10, "apa", "Naps help ^."),
        ("Naps help", 9, "apa", "Naps help ^"),
        ("Naps help [@a].", 15, "apa", "Naps help [@a]^."),
        ("Naps  help", 5, "apa", "Naps ^ help"),
        ("Naps help.", 10, "numbers", "Naps help.^"),
        ("", 0, "apa", "^"),
    ],
)
def test_a_citation_in_words_stands_before_the_full_stop(text: str, at: int, style: str, made: str) -> None:
    got = _js(f"placed({json.dumps(text)}, {at}, {json.dumps(style)})")
    assert got["text"][: got["at"]] + "^" + got["text"][got["at"] :] == made


def test_what_a_tester_who_had_never_seen_the_form_ran_into() -> None:
    form = (JS / "documents-cite-form.js").read_text(encoding="utf-8")
    #: The dropdown over the select says "change" alone, so the preview stayed on the last style.
    assert 'picked.addEventListener("change", paint)' in form
    #: A new source is on offer before a word is typed, and a form left by Escape is not lost.
    assert 'label: "A new source"' in form
    assert "open.left = !answer" in form and "(!source && open.left)" in form
    commands = (JS / "documents-commands.js").read_text(encoding="utf-8")
    assert 'label: "Cite a source"' in commands
