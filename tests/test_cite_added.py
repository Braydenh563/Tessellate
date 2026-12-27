"""An added style (a .csl file) run by citeproc-js in the page: documents-cite-styles.js between its markers.

It must answer as a built-in style does (cite-engine.js `plan` and `written`), so every view needs one path only.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
FRONTEND = ROOT / "frontend"
STYLES = ROOT / "tests" / "fixtures" / "csl"

DOC = """---
citations: mine
---
One [@smith, p. 4] and [@who][@ada]. [-@smith] again.

[@smith]: Smith, Jane Ann; Lee, Kim (2020). "On *tiling*". In Nature, 12(3), 4-9. <https://doi.org/10.1/x>.
[@who]: World Health Organization (2021-03-04). "Sleep and health?". <https://www.who.int/a_b> Accessed 2026-12-01.
[@ada]: Ada, B.; Cole, D. (2019). "Chapter one". In The Big Book, pp. 10-20.
"""

PROGRAM = """
const fs = require("fs"), vm = require("vm");
const read = (f) => fs.readFileSync(f, "utf8");
const [front, style, text] = [%s, %s, %s];
const ctx = { console };
ctx.window = ctx;
vm.createContext(ctx);
vm.runInContext(read(front + "/vendor/citeproc/citeproc.min.js"), ctx);
vm.runInContext(read(front + "/js/cite-engine.js"), ctx);
const source = read(front + "/js/documents-cite-styles.js");
const region = source.slice(source.indexOf("// CITE-STYLES-BEGIN"), source.indexOf("// CITE-STYLES-END"));
vm.runInContext("(() => { const Engine = window.CiteEngine;" + region + "; Object.assign(window, { writerOf, markdown, located, item }); })()", ctx);
const words = (lang) => read(front + `/vendor/citeproc/locales-${lang}.xml`);
const locales = { "en-US": words("en-US"), "en-GB": words("en-GB") };
%s
"""


def node(script: str, style: str = "ieee", text: str = DOC):
    if not shutil.which("node"):
        pytest.skip("node is not installed")
    program = PROGRAM % (json.dumps(str(FRONTEND)), json.dumps(str(STYLES / f"{style}.csl")), json.dumps(text), script)
    done = subprocess.run(["node", "-e", program], capture_output=True, text=True, timeout=90, check=False)
    assert done.returncode == 0, done.stderr[-2000:]
    return json.loads(done.stdout)


PLAN = """
const writer = ctx.writerOf(ctx.CSL, read(style), locales, "References");
ctx.CiteEngine.custom = () => writer;
const plan = ctx.CiteEngine.plan(text);
console.log(JSON.stringify({ marks: plan.marks.map((m) => m.words), said: plan.marks.map((m) => m.said.map((s) => s.text)),
  entries: plan.entries.map((e) => [e.key, e.text]), notes: plan.notes || null, heading: plan.heading,
  again: ctx.CiteEngine.plan(text.replace("p. 4", "p. 5")).marks[0].words, written: ctx.CiteEngine.written(text) }));
"""


def test_ieee_keeps_citation_order_and_its_own_numbers():
    out = node(PLAN)
    assert out["marks"] == ["[1, p. 4]", "[2], [3]", "[1]"]
    assert [key for key, _ in out["entries"]] == ["smith", "who", "ada"]
    assert out["entries"][0][1] == "[1] J. A. Smith and K. Lee, “On tiling,” *Nature*, vol. 12, no. 3, pp. 4–9, 2020, doi: 10.1/x."
    assert out["again"] == "[1, p. 5]", "a changed page is written again, not read from the last answer"
    assert out["written"].startswith("One [1, p. 4] and [2], [3]. [1] again.")
    assert "citations:" not in out["written"] and "[@" not in out["written"]
    assert "## References\n\n[1] J. A. Smith" in out["written"]


def test_nature_writes_raised_numbers_as_the_renderer_raises_them():
    out = node(PLAN, "nature")
    assert out["marks"] == ["<sup>1</sup>", "<sup>2,3</sup>", "<sup>1</sup>"]
    assert out["entries"][0][1] == "1. Smith, J. A. & Lee, K. On tiling. *Nature* **12**, 4–9 (2020)."


def test_a_footnote_style_is_written_as_numbered_notes():
    out = node(PLAN, "footnote")
    assert out["marks"] == ["[^csl-1]", "[^csl-2]", "[^csl-3]"]
    assert out["said"] == [["<sup>1</sup>"], ["<sup>2</sup>"], ["<sup>3</sup>"]]
    assert out["notes"][0] == "Smith and Lee, *On tiling*, 4."
    assert out["entries"] == [] and out["heading"] == ""
    assert "[^csl-1]: Smith and Lee, *On tiling*, 4." in out["written"] and "## " not in out["written"]


def test_the_processors_html_becomes_this_apps_markdown():
    script = """console.log(JSON.stringify([
      ctx.markdown('<div class="csl-entry"><i>An <span style="font-style:normal">E. coli</span> story</i>, <b>12</b> &#38; more</div>'),
      ctx.markdown('  <div class="csl-entry">\\n    <div class="csl-left-margin">[1]</div><div class="csl-right-inline">Text <sup>2</sup>.</div>\\n  </div>'),
      ctx.markdown('a <img src=x onerror=alert(1)> &lt;script&gt; b'),
      ["p. 12", "12-14", "ch. 2", "at the end"].map(ctx.located),
    ]));"""
    one, two, three, locators = node(script)
    assert one == "*An* E. coli *story*, **12** & more"
    assert two == "[1] Text <sup>2</sup>."
    assert "onerror" not in three and three.startswith("a ")
    assert locators == [{"label": "page", "locator": "12"}, {"label": "page", "locator": "12-14"}, {"label": "chapter", "locator": "2"}, {"suffix": ", at the end"}]


def test_a_missing_style_is_numbered_notes_and_one_still_coming_changes_nothing():
    script = """const E = ctx.CiteEngine;
    E.custom = () => undefined;
    const waiting = { pending: E.plan(text).pending, words: E.plan(text).marks[0].words, written: E.written(text) === text };
    E.custom = () => null;
    const gone = E.plan(text);
    console.log(JSON.stringify({ waiting, gone: [gone.style, gone.missing], written: E.written(text).includes("[^smith]") }));"""
    out = node(script)
    assert out == {"waiting": {"pending": True, "words": "[@smith, p. 4]", "written": True}, "gone": ["numbers", "mine"], "written": True}


def test_a_footnote_style_with_no_list_asks_for_no_heading():
    script = """const w = ctx.writerOf(ctx.CSL, read(style), locales, "Bibliography"); console.log(JSON.stringify([w.heading, w.note]));"""
    assert node(script, "footnote") == ["", True]
    assert node(script) == ["Bibliography", False]


EDITS = """
const make = () => ctx.writerOf(ctx.CSL, read(style), locales, "References");
const kept = make();
let rebuilt = 0;
const keys = Array.from({ length: 12 }, (_, i) => `k${i}`);
const lines = keys.map((key, i) => `[@${key}]: Name${i %% 5}, A. (${2001 + (i %% 4)}). "Work ${i}". In Paper, ${i + 1}(2), 4-9.`);
let body = keys.concat(keys.slice(0, 5)).map((key, i) => `Said ${i} [@${key}].`);
const steps = [
  (b) => b, (b) => b.with(3, "Said 3 [@k3, p. 8]."), (b) => b.toSpliced(6, 0, "New [@k0][@k9, 4]."), (b) => b.toSpliced(2, 1),
  (b) => b.with(0, "Said 0 [@k11]."), (b) => b.toSpliced(0, 0, "First [@k7]."), (b) => [...b, "Last [-@k7]."], (b) => b.slice(0, -1), (b) => b.toReversed(),
];
const out = steps.map((step) => {
  body = step(body);
  const text = body.join("\\n\\n") + "\\n\\n" + lines.join("\\n");
  const say = (writer) => {
    ctx.CiteEngine.custom = () => writer;
    const plan = ctx.CiteEngine.plan(text, "mine");
    return { marks: plan.marks.map((m) => m.words), entries: plan.entries, notes: plan.notes };
  };
  const at = ctx.CSL.Engine.prototype.rebuildProcessorState;
  let whole = 0;
  ctx.CSL.Engine.prototype.rebuildProcessorState = function (...given) { whole += 1; return at.apply(this, given); };
  const now = say(kept);
  ctx.CSL.Engine.prototype.rebuildProcessorState = at;
  return { now, fresh: say(make()), whole };
});
console.log(JSON.stringify(out));
"""


@pytest.mark.parametrize("style", ["ieee", "footnote", "nature"])
def test_a_changed_citation_is_written_alone_and_reads_as_a_whole_rebuild_does(style: str):
    out = node(EDITS.replace("%%", "%"), style)
    for index, step in enumerate(out):
        assert step["now"] == step["fresh"], (style, index)
    #: Only the first writing, a citation gone and the whole text turned round build every citation again; going back to
    #: a text just written (the step before the last) is the answer kept.
    assert [step["whole"] for step in out] == [1, 0, 0, 1, 0, 0, 0, 0, 1]
