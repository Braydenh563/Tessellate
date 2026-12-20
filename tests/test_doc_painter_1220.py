"""Source text: the pick-up and the paint run under node; the wiring is pinned as text and the drawn button is measured in the app.

L-documents-257: the format painter. `docAlign.painter.pick` and `.apply` (the PAINTER block of documents-painter.js) are pure text in, text out; they reuse the
line kinds and the alignment of documents-md-actions.js, which is evaluated beside them with the DOM stubbed."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "frontend" / "js"
NODE = shutil.which("node")
needs_node = pytest.mark.skipif(NODE is None, reason="node is not installed")

DRIVER = """
const fs = require("fs");
global.window = global;
global.addEventListener = () => {};
global.document = { addEventListener() {} };
global.MD_INLINE_MARKS = { bold: "**", italic: "*", strike: "~~", code: "`", highlight: "==" };
(0, eval)(fs.readFileSync(process.argv[2], "utf8"));
const src = fs.readFileSync(process.argv[3], "utf8");
const body = src.split("// PAINTER-BEGIN")[1].split("// PAINTER-END")[0];
const P = (0, eval)("(() => {" + body + "; return { scan, pick, apply, describe, wordAt }; })()");
const cases = JSON.parse(process.argv[4]);
console.log(JSON.stringify(cases.map(([op, ...a]) => {
  if (op === "paint") { const [from, fa, fb, to, ta, tb] = a; return P.apply(to, ta, tb, P.pick(from, fa, fb)); }
  if (op === "pick") return P.pick(...a);
  if (op === "describe") return P.describe(P.pick(...a));
  if (op === "word") return P.wordAt(...a);
})));
"""


def run(*cases: list) -> list:
    out = subprocess.run(
        [NODE, "-e", DRIVER, "x", str(JS / "documents-md-actions.js"), str(JS / "documents-painter.js"), json.dumps(cases)],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    return json.loads(out)


def split(marked: str) -> tuple[str, int, int]:
    """`text` with the selection between `[` and `]`, or one `^` for a caret."""
    if "^" in marked:
        at = marked.index("^")
        return marked.replace("^", "", 1), at, at
    a = marked.index("[")
    b = marked.index("]") - 1
    return marked.replace("[", "", 1).replace("]", "", 1), a, b


def paint(source: str, target: str) -> str | None:
    """The target after painting the source's format over its selection; None when nothing changes."""
    text, a, b = split(source)
    dest, c, d = split(target)
    [done] = run(["paint", text, a, b, dest, c, d])
    return None if done is None else done["value"]


@needs_node
@pytest.mark.parametrize(
    ("source", "target", "expected"),
    [
        ("**bo^ld**", "one [plain] two", "one **plain** two"),
        ("*it^al*", "one [plain] two", "one *plain* two"),
        ("~~st^ruck~~", "[plain]", "~~plain~~"),
        ("`co^de`", "x [word] y", "x `word` y"),
        ("==hi^gh==", "x [word] y", "x ==word== y"),
        ("==red|hi^gh==", "x [word] y", "x ==red|word== y"),
        ("++blue|in^k++", "x [word] y", "x ++blue|word++ y"),
        ("<sup>su^p</sup>", "x [two] y", "x <sup>two</sup> y"),
        ("<sub>su^b</sub>", "x [two] y", "x <sub>two</sub> y"),
        ("<u>un^der</u>", "x [two] y", "x <u>two</u> y"),
        ("***bo^th***", "x [two] y", "x ***two*** y"),
        ("==**bo^th**==", "x [two] y", "x ==**two**== y"),
    ],
)
def test_inline_marks_are_picked_up_and_painted(source: str, target: str, expected: str) -> None:
    assert paint(source, target) == expected


@needs_node
def test_painting_replaces_what_the_words_had() -> None:
    assert paint("*it^al*", "one [**old**] two") == "one *old* two"
    assert paint("plain^ text", "a **[bold]** b") == "a bold b"
    assert paint("**b^**", "a ==[x]== b") == "a **x** b"
    #: Plain text is a format too: painting it clears the marks, the highlight and the colour included.
    assert paint("plain^ text", "[==a== and **b** and ++red|c++]") == "a and b and c"


@needs_node
def test_a_mark_that_holds_the_words_and_more_is_cut_around_them() -> None:
    assert paint("plain^ text", "**a [b] c**") == "**a** b **c**"
    assert paint("plain^ text", "**[a] b**") == "a **b**"
    assert paint("plain^ text", "**a [b]**") == "**a** b"
    assert paint("plain^ text", "==**a [b] c**==") == "==**a**== b ==**c**=="
    assert paint("*x^*", "**a [b] c**") == "**a** *b* **c**"


@needs_node
def test_the_spaces_beside_the_words_stay_outside_the_markers() -> None:
    assert paint("**b^**", "a[ b ]c") == "a **b** c"
    assert paint("**b^**", "[one\ntwo]") == "**one**\n**two**"
    assert paint("**b^**", "[one\n\ntwo]") == "**one**\n\n**two**"


@needs_node
def test_the_format_already_there_changes_nothing() -> None:
    assert paint("**b^**", "**[x]**") is None
    assert paint("# He^ad", "# [Title]") is None
    assert paint("plain^ text", "[plain]") is None


@needs_node
def test_the_block_kind_is_picked_up_and_painted() -> None:
    assert paint("## Hea^ding", "[plain] words") == "## plain words"
    assert paint("## Hea^ding", "- [item]") == "## item"
    assert paint("- ite^m", "# [Title] words") == "- Title words"
    assert paint("> quo^te", "[plain]") == "> plain"
    assert paint("1. fir^st", "[plain]") == "1. plain"
    assert paint("- [ ] ta^sk", "[plain]") == "- [ ] plain"
    assert paint("plain^ line", "# [Title]") == "Title"
    assert paint("plain^ line", "> [quoted]") == "quoted"
    assert paint("plain^ line", "- [item]") == "item"


@needs_node
def test_inline_and_block_come_together_and_land_on_the_words() -> None:
    text, a, b = split("## **Hea^d**")
    dest, c, d = split("one\n\n[two] three")
    [done] = run(["paint", text, a, b, dest, c, d])
    assert done["value"] == "one\n\n## **two** three"
    assert done["value"][done["from"] : done["to"]] == "**two**"


@needs_node
def test_alignment_is_picked_up_and_painted_on_plain_paragraphs_only() -> None:
    assert paint('<p align="center">hel^lo</p>', "[plain] text") == '<p align="center">plain text</p>'
    assert paint('<p align="center">hel^lo</p>', '<p align="right">[plain] text</p>') == '<p align="center">plain text</p>'
    assert paint("plain^ text", '<p align="right">[ab]</p>') == "ab"
    #: A heading cannot be aligned, so a heading painted with a centred paragraph becomes that paragraph; a heading painted with a heading stays one.
    assert paint('<p align="center">hel^lo</p>', "# [Title]") == '<p align="center">Title</p>'
    assert paint("## He^ad", '<p align="center">[Title]</p>') == "## Title"


@needs_node
def test_pick_reads_the_marks_around_a_caret_a_selection_and_a_whole_mark() -> None:
    [caret, edge, inside, whole, none] = run(
        ["pick", "a **bold** b", 6, 6],
        ["pick", "a **bold** b", 9, 9],
        ["pick", "a **bold word** b", 4, 8],
        ["pick", "a **bold** b", 2, 10],
        ["pick", "a **bold** b", 0, 1],
    )
    assert [m["kind"] for m in caret["inline"]] == ["bold"]
    assert edge["inline"] == [] and none["inline"] == []
    assert [m["kind"] for m in inside["inline"]] == ["bold"]
    assert [m["kind"] for m in whole["inline"]] == ["bold"]


@needs_node
def test_pick_keeps_a_colour_and_does_not_read_code_as_marks() -> None:
    [coloured, code] = run(["pick", "x ==red|hi== y", 9, 9], ["pick", "x `**not bold**` y", 8, 8])
    assert coloured["inline"] == [{"kind": "highlight", "attr": "red"}]
    assert [m["kind"] for m in code["inline"]] == ["code"]


@needs_node
def test_a_line_inside_a_list_or_quote_reads_its_kind() -> None:
    [task, quote, heading] = run(["pick", "- [x] a", 7, 7], ["pick", "> a", 3, 3], ["pick", "### a", 5, 5])
    assert task["block"]["kind"] == "task"
    assert quote["block"] == {"kind": "", "quote": True, "align": ""}
    assert heading["block"]["kind"] == "h3"


@needs_node
def test_the_word_under_a_click_and_the_notice_words() -> None:
    [word, space, apostrophe, desc, plain] = run(
        ["word", "hello world", 2],
        ["word", "a  b", 2],
        ["word", "it's here", 2],
        ["describe", "## **x|**", 6, 6],
        ["describe", "plain", 2, 2],
    )
    assert word == [0, 5] and space is None and apostrophe == [0, 4]
    assert desc == "bold, heading 2" and plain == "plain text"


def test_the_wiring_and_the_help_say_the_same_words() -> None:
    from tessellate.ai.help_topics_core import HELP_TOPICS
    from tessellate.ai.help_topics_more import HELP_GROUPS, TOPIC_META

    app = (JS / "app.js").read_text(encoding="utf-8")
    assert app.index('"/js/documents-md-actions.js"') < app.index('"/js/documents-painter.js"')
    assert "documents-painter.js" in (ROOT / "tests" / "_app_js.py").read_text(encoding="utf-8")
    actions = (JS / "documents-md-actions.js").read_text(encoding="utf-8")
    assert 'painter: { custom: "painter" }' in actions and "docAlign.painter" in actions
    html = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    assert 'data-md="painter" aria-pressed="false"' in html and 'aria-label="Format painter"' in html
    commands = (JS / "documents-commands.js").read_text(encoding="utf-8")
    assert 'id: "painter"' in commands and 'label: "Format painter: pick up the formatting here, then select text to apply it"' in commands
    painter = (JS / "documents-painter.js").read_text(encoding="utf-8")
    assert 'event.key !== "Escape"' in painter and "docUndoBreak();" in painter and "armed = null;" in painter
    assert "documents-painter" in TOPIC_META and "documents-painter" in dict(HELP_GROUPS)["Documents and code"]
    guide = str(next(t["body"] for t in HELP_TOPICS if t["id"] == "documents-painter"))
    assert "Format painter" in guide and "Esc" in guide and "One Undo" in guide
