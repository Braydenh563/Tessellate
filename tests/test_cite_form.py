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
        ("Ursula K. Le Guin", ["Le Guin, Ursula K."]),
        ("Martin Luther King Jr.", ["King, Martin Luther, Jr."]),
        ("Martin Luther King, Jr.", ["King, Martin Luther, Jr."]),
        ("King Jr., Martin Luther; Lee, Kim", ["King, Martin Luther, Jr.", "Lee, Kim"]),
        ("King, Martin Luther, Jr.", ["King, Martin Luther, Jr."]),
        ("Mary Smith III", ["Smith, Mary, III"]),
        ("Johns, Adrian, Baron, Sabrina", ["Johns, Adrian", "Baron, Sabrina"]),
        ("Johns, A., Baron, S., & Ito, R.", ["Johns, A.", "Baron, S.", "Ito, R."]),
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
    #: A document with no source yet starts in the style chosen last, else APA; what a look-up says stands in the form.
    assert "docCite.lastStyle(Engine.styleOf(text).id)" in form and "refuse(it.url, error.message)" in form and "toast(" not in form


# --- a pasted entry, a DOI and what a look-up brings (L-documents-9600, L-documents-9601) ---

BIB = r"""
@article{lecun2015deep,
  title={Deep {L}earning},
  author={LeCun, Yann and Bengio, Yoshua and {World Health Organization} and G{\"o}del, Kurt},
  journal="Nature",
  volume=521, number={7553},
  pages={436--444},
  year={2015}, month=may,
  doi={10.1038/nature14539}
}
@book{walker, author = "Matthew P. Walker", title = "Why we sleep \& dream", publisher = {Penguin}, year = 2017}
"""
RIS = "TY  - JOUR\r\nAU  - Lee, Kim\r\nAU  - Ito, Ren\r\nTI  - Short naps\r\nT2  - Sleep\r\nVL  - 12\r\nIS  - 3\r\nSP  - 44\r\nEP  - 59\r\nPY  - 2020/03/04/\r\nDO  - 10.1000/xyz\r\nER  - \r\n"


@pytest.mark.parametrize("flat", [False, True], ids=["as copied", "in a box of one line"])
def test_a_pasted_entry_fills_the_form(flat: bool) -> None:
    bib, ris = (text.replace("\r", "").replace("\n", "") if flat else text for text in (BIB, RIS))
    one, two = _js(f"pasted({json.dumps(bib)})")
    assert one["title"] == "Deep Learning"
    assert one["authors"] == ["LeCun, Yann", "Bengio, Yoshua", "World Health Organization", "Gödel, Kurt"]
    assert (one["date"], one["where"], one["detail"], one["part"]) == ("2015-05", "Nature", "521(7553), 436-444", True)
    assert one["url"] == "https://doi.org/10.1038/nature14539"
    assert (two["title"], two["authors"], two["where"], two["date"], two["part"]) == ("Why we sleep & dream", ["Walker, Matthew P."], "Penguin", "2017", False)
    (got,) = _js(f"pasted({json.dumps(ris)})")
    assert (got["title"], got["authors"], got["date"]) == ("Short naps", ["Lee, Kim", "Ito, Ren"], "2020-03-04")
    assert (got["where"], got["detail"], got["part"], got["url"]) == ("Sleep", "12(3), 44-59", True, "https://doi.org/10.1000/xyz")


def test_a_pasted_entry_is_kept_as_one_line_that_reads_back() -> None:
    line = _js(f"Engine.write(factsOf({json.dumps(BIB)}))")
    assert line.startswith("LeCun, Yann; Bengio, Yoshua; World Health Organization; Gödel, Kurt (2015-05). \"Deep Learning\". In Nature, 521(7553), 436-444.")
    assert _js(f"Engine.parse({json.dumps(line)}).title") == "Deep Learning"


@pytest.mark.parametrize("typed", ["words @home {and", "TY is a tag", "a = {b}", "me@book.org"])
def test_ordinary_words_are_no_entry(typed: str) -> None:
    assert _js(f"pasted({json.dumps(typed)})") == []


@pytest.mark.parametrize("typed", ["10.1038/nature14539", "doi:10.1038/nature14539", "DOI: 10.1038/nature14539.", "https://dx.doi.org/10.1038/nature14539"])
def test_a_doi_is_an_address_to_look_up(typed: str) -> None:
    got = _js(f"factsOf({json.dumps(typed)})")
    assert got["url"] == "https://doi.org/10.1038/nature14539" and got["title"] == ""


def test_a_saved_link_fills_in_what_its_page_said() -> None:
    facts = {"site": "Nature", "author": "LeCun, Yann; Bengio, Yoshua", "published": "2015-05-27", "journal": "Nature", "volume": "521(7553), 436-444"}
    got = _js(f"factsOf('[Deep learning](https://ex.org/a)', {json.dumps(facts)})")
    assert got["title"] == "Deep learning" and got["authors"] == ["LeCun, Yann", "Bengio, Yoshua"] and got["date"] == "2015-05-27"
    assert got["part"] is True and got["where"] == "Nature" and got["detail"] == "521(7553), 436-444" and got["url"] == "https://ex.org/a"
    form = (JS / "documents-cite-form.js").read_text(encoding="utf-8")
    assert "chosen.row?.facts" in form, "the picker's own row carries them"
