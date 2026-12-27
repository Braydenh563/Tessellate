"""Emptying a reading in a gallery card goes through the bin (L581), and a refused save puts the words back.

The card's click-to-edit box used to send an empty `text` to the analyse
route, which cleared the field for good. An empty save now deletes the whole
reading the way the workspace and the lightbox do, so Undo can bring it back.
"""

from __future__ import annotations

import pytest

from tests._js_run import function, run

_STANDS = """
const box = { on: {}, addEventListener(type, fn) { this.on[type] = fn; }, focus() {}, select() {}, setAttribute() {} };
const document = { createElement: () => box }, autoGrow = () => {}, did = [];
const toast = (m) => did.push("toast " + m), voiceLine = () => "";
const ocrBinField = async (row, kind) => (did.push("bin " + kind), "was");
const ocrOfferBinUndo = () => did.push("undo offered");
let refuse = false;
const analyseMediaRow = async (row, kind, { text }) => {
  if (refuse) throw new Error("Busy");
  did.push("send " + kind + " " + text);
  return { ocr_text: text, vision_ocr_text: text, vision_ocr_model: "m2" };
};
const image = { ocr_text: "Old", vision_ocr_text: "Old", vision_ocr_model: "m1" };
const shown = { querySelector: () => null, classList: { remove() {} }, replaceChildren() {} };
const show = (text, model) => did.push("show " + text + (model === undefined ? "" : " " + model));
"""


@pytest.mark.parametrize(("kind", "was", "after"), [("ocr", "", ""), ("vision-ocr", " m1", " m2")])
def test_an_edit_saves_reverts_or_bins(kind, was, after):
    said = run(
        function("library-ocr-reads.js", "editReading"),
        _STANDS,
        f"""
        const type = async (words) => {{ editReading(image, shown, "{kind}", "Text", show); box.value = words; await box.on.blur(); return did.splice(0); }};
        const same = await type("Old"), saved = await type("New"), emptied = await type(" ");
        refuse = true;
        return [same, saved, emptied, await type("New")];
        """,
    )
    assert said == [
        [f"show Old{was}"],
        [f"show New{was}", f"send {kind} New", f"show New{after}"],
        ["show  ", f"bin {kind}", "undo offered"],  # no words, and no badge
        [f"show New{was}", f"show Old{was}", "toast Busy"],
    ]
