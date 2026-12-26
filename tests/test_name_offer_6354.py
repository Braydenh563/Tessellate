"""Source text: the offer is pressed in a browser; what it reads is run here, in node, from mention.js (L-general-6354).

The reader is run in node against mention.js's own code; the offer itself was driven in the app (CLAUDE.md 5).
"""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from tests._app_js import app_js_text


ROOT = Path(__file__).resolve().parents[1]
MENTION = (ROOT / "frontend/js/mention.js").read_text(encoding="utf-8")


def _between(mark):
    return MENTION.split(f"// {mark}-BEGIN", 1)[1].split(f"// {mark}-END", 1)[0]


PEOPLE = [
    {"contact": 1, "entity": None, "name": "Ada Lovelace", "names": ["Ada Lovelace", "Countess Lovelace"]},
    {"contact": 2, "entity": None, "name": "Will", "names": ["Will"]},
    {"contact": 3, "entity": None, "name": "Sam Lee", "names": ["Sam Lee"]},
    {"contact": 4, "entity": None, "name": "Sam Lee", "names": ["Sam Lee"]},
    {"contact": None, "entity": 9, "name": "Grace Hopper", "names": ["Grace Hopper"]},
    {"contact": 5, "entity": None, "name": "May", "names": ["May"]},
    {"contact": 6, "entity": None, "name": "A", "names": ["A"]},
]


def read(*texts):
    script = f"""
    {_between("MENTION-READER")}
    {_between("MENTION-NAMED")}
    const dir = mentionDirectory({json.dumps(PEOPLE)});
    console.log(JSON.stringify({json.dumps(texts)}.map((t) => namedIn(t, dir))));
    """
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout
    return json.loads(out)


def test_a_contacts_name_at_the_caret_is_read_with_its_link():
    full, other, lower, stop = read("I met Ada Lovelace", "with the Countess Lovelace ", "saw ada lovelace,", "(Ada Lovelace)")
    assert (full["words"], full["link"]) == ("Ada Lovelace", "[[@Ada Lovelace]]")
    assert full["start"] == len("I met ")
    assert full["end"] == len("I met Ada Lovelace")
    assert other["link"] == "[[@Ada Lovelace|Countess Lovelace]]"
    assert lower["link"] == "[[@Ada Lovelace|ada lovelace]]"
    assert stop["words"] == "Ada Lovelace"


def test_nothing_is_offered_where_a_name_is_not_meant():
    none = [
        "I will",                       # one word, not written as the name is
        "Ada Lovelaces",                # part of a longer word
        "@Ada Lovelace",                # already a mention
        "[[@Ada Lovelace",              # inside a link being written
        "[[Ada Lovelace",               # a note's title
        "`Ada Lovelace",                # code
        "see https://x.test/?n=Will",
        "met Sam Lee",                  # two contacts have it
        "read Grace Hopper",            # nobody's contact yet
        "[[@Ada Lovelace]] then Ada Lovelace",  # linked already
        "Ada\nLovelace",
    ]
    assert read(*none) == [None] * len(none)
    assert read("then Will")[0]["link"] == "[[@Will]]"


def test_nothing_is_offered_inside_code_or_markup():
    none = [
        "```\nAda Lovelace",
        "~~~py\nx = 1\nAda Lovelace",
        "````\n```\nAda Lovelace",            # a shorter fence does not close a longer one
        "text\n\n    Ada Lovelace",             # four spaces after a blank line
        "\tAda Lovelace",
        "text\n\n    one\n\n    Ada Lovelace",
        "- item\n\n```\nAda Lovelace",
        "<!-- Ada Lovelace",
        "<!--\nasked\nAda Lovelace",
        "see [Ada Lovelace",
        "[words](Ada Lovelace",
        "<span title=\"Ada Lovelace",
        "a `code\nover lines Ada Lovelace",
        "---\ntitle: x\nby: Ada Lovelace",       # front matter
        "> ```\n> Ada Lovelace",                 # a fence in a quote
    ]
    assert read(*none) == [None] * len(none)


def test_a_name_after_code_or_markup_is_still_offered():
    found = [
        "```\ncode\n```\nAda Lovelace",
        "<!-- x --> Ada Lovelace",
        "- one\n    - Ada Lovelace",              # a nested list item
        "- one\n\n    and Ada Lovelace",           # a list item's second paragraph
        "a line\n    Ada Lovelace",               # a paragraph's own next line
        "- [ ] ask Ada Lovelace ",
        "[a](https://x.test) Ada Lovelace",
        "`code` Ada Lovelace",
        "2 < 3 and Ada Lovelace",
        "---\ntitle: x\n---\nAda Lovelace",
    ]
    assert [r and r["words"] for r in read(*found)] == ["Ada Lovelace"] * len(found)


def test_an_everyday_word_is_offered_only_where_it_cannot_be_the_word():
    none = [
        "Will", "Will ", "Fine. Will ", "- [ ] Will ", "> Will ", "# Will", "May ", "A ", "I saw A", "and then a",
        "in May", "by May ", "since May", "last May", "early May", "on 3 May", "the Will",
    ]
    assert read(*none) == [None] * len(none)
    found = read("ask Will ", "I told May", "lunch with May,", "then Will")
    assert [r and r["words"] for r in found] == ["Will", "May", "May", "Will"]


def test_the_offer_is_one_press_to_take_and_one_to_stop():
    js = app_js_text()
    offer = (ROOT / "frontend/js/name-offer.js").read_text(encoding="utf-8")
    assert "Stop offering" in offer
    assert 'prefs.set("nameOffer", "off")' in offer
    assert 'prefs.get("nameOffer", "on")' in js
    assert 'id: "pref-name-offer"' in (ROOT / "frontend/js/settings-rows.js").read_text(encoding="utf-8")
    html = (ROOT / "frontend/surfaces/settings.html").read_text(encoding="utf-8")
    assert 'id="pref-name-offer"' in html


def test_taking_the_offer_is_an_undo_step_of_its_own():
    """Source text: Ctrl+Z is the browser's and CodeMirror's, pressed in the app (CLAUDE.md 5); this keeps both ways in."""
    offer = (ROOT / "frontend/js/name-offer.js").read_text(encoding="utf-8").split("function linkIn", 1)[1].split("function stop", 1)[0]
    assert "docUndoBreak" in offer and 'execCommand("insertText"' in offer
    assert offer.index("execCommand") < offer.index("editorSplice(surface")


def test_a_board_keeps_its_box_open_while_the_offer_has_the_keyboard():
    """Source text: a blur handler, driven in the app (CLAUDE.md 5): without it Tab ended the edit and Enter did nothing."""
    hold = (ROOT / "frontend/js/whiteboard-undo.js").read_text(encoding="utf-8").split("function wbHoldEdit", 1)[1][:900]
    assert hold.count(".name-offer") == 1 and hold.count("closest?.(holds)") == 2


def test_one_list_of_the_boxes_that_draw_links():
    """Source text: which field is offered a link is markup and one set, pressed in the app (CLAUDE.md 5)."""
    js = "".join(p.read_text(encoding="utf-8") for p in (ROOT / "frontend/js").glob("*.js"))
    assert js.count("note|document|board|topic|comment") == 1
    assert 'input.dataset.mention = "links"' in (ROOT / "frontend/js/documents-comments.js").read_text(encoding="utf-8")


def test_a_goal_and_a_list_are_named_with_the_at_menu_and_read_by_the_one_reader():
    """Source text: the menu is opened in a browser; the fields only have to ask for it."""
    goals = (ROOT / "frontend/js/goals-view.js").read_text(encoding="utf-8")
    assert goals.count("mention: true") == 2 and "shownWords" not in goals and "wikiLinks.words(goal.title)" in goals
    assert 'id="goal-new-name" data-mention' in (ROOT / "frontend/index.html").read_text(encoding="utf-8")


def test_a_phones_composed_and_suggested_words_count_as_typing():
    """The pattern the input listener tests, run here on the types a keyboard sends."""
    boot = (ROOT / "frontend/js/editor-boot.js").read_text(encoding="utf-8")
    pattern = boot.split("editorHandleInput(surface, /", 1)[1].split("/.test(event.inputType)", 1)[0]
    kinds = ["insertText", "insertCompositionText", "insertReplacementText", "insertFromPaste", "deleteContentBackward", "insertFromDrop"]
    out = subprocess.run(["node", "-e", f"console.log(JSON.stringify({json.dumps(kinds)}.map((k) => /{pattern}/.test(k))))"], capture_output=True, text=True, check=True).stdout
    assert json.loads(out) == [True, True, True, False, False, False]


def test_a_press_on_the_offer_reaches_nothing_that_closes_on_an_outside_press():
    """Source text: pressed in the app on a board comment (CLAUDE.md 5); only the listener's place is kept here."""
    offer = (ROOT / "frontend/js/name-offer.js").read_text(encoding="utf-8")
    assert 'window.addEventListener("pointerdown"' in offer and "offer.bar.contains(event.target) ? event.stopPropagation() : close()" in offer


def test_a_key_the_mention_menu_took_is_not_the_name_dialogs_too():
    """Enter on a row of the "@" list picks it and Escape puts the list away; neither ends the "Rename it" dialog."""
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    dialogs = str(Path(__file__).resolve().parents[1] / "frontend" / "js" / "dialogs.js")
    script = """
const vm = require("vm"), fs = require("fs");
const el = () => ({ dataset: {}, value: "Visit", setAttribute() {}, append() {}, appendChild() {}, focus() {}, select() {},
  addEventListener() {}, classList: { add() {} }, checkValidity: () => true, setCustomValidity() {} });
const inert = new Proxy(function () {}, { get: () => inert, apply: () => inert });
const box = vm.createContext({ window: inert, document: { createElement: el, addEventListener() {} }, smallButton: el, console });
for (const name of ["confirmDialog", "promptDialog"]) box[name] = undefined;
vm.runInContext(fs.readFileSync(process.argv[1], "utf8"), box);
let keys; const answers = [];
box.dialogLife = (overlay, done, opts) => { keys = opts.keys; return { close: (a) => answers.push(a), open() {} }; };
box.confirmDialog.host = () => null;
box.promptDialog("Rename it", "Visit", { mention: true });
for (const key of ["Enter", "Escape"]) {
  const taken = keys({ key, defaultPrevented: true, target: el(), preventDefault() {}, stopPropagation() {} });
  if (!taken) answers.push("dialog took " + key);
}
process.stdout.write(JSON.stringify(answers));
"""
    done = subprocess.run([node, "-e", script, dialogs], capture_output=True, text=True, timeout=30)
    assert done.returncode == 0, done.stderr
    assert json.loads(done.stdout) == []
