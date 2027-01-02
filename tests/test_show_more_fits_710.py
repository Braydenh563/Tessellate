"""Source text: the card is built in the browser; the fold is measured in scratchpad/ui-sweeps/showmore710.js.

L-chat-710: Show more never toggles nothing on a note the list holds a part of.

Measured before the fix (scratchpad/ui-sweeps/showmore710.js, 1440 px): a
320-character note, sent as a 300-character preview, kept its guessed toggle
and a click changed the body's height from 91 px to 91 px. The measurement
that takes the toggle back off was skipped for every trimmed row. Now a
trimmed preview that fits is read whole when its word count says the whole
may fit too, and the whole text is measured; a really long note is never read.
"""

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parent.parent
CARDS = (ROOT / "frontend" / "js" / "note-cards.js").read_text(encoding="utf-8")
CARD = (ROOT / "frontend" / "js" / "entry-card.js").read_text(encoding="utf-8")

pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")


def _run(words_shown: int, whole_words: int, tall: int = 60) -> list[str]:
    block = re.search(r"^const noteClampFit = new ResizeObserver\(.*?^\}\);", CARDS, re.S | re.M)
    # noteWholeMayFit lives inside the observer's callback (the global-name ratchet), so the block carries it.
    assert block and "  function noteWholeMayFit(target) {" in block.group(0)
    script = f"""
const log = [];
let callback = null;
globalThis.ResizeObserver = class {{ constructor(fn) {{ callback = fn; }} unobserve() {{ log.push("unobserve"); }} observe() {{}} }};
// Four lines of 20 px are the clamp's room; the preview shown takes three of them.
globalThis.getComputedStyle = () => ({{ lineHeight: "20px", getPropertyValue: () => "4" }});
{block.group(0)}
callback([{{ target: {{
  isConnected: true, clientHeight: 60, scrollHeight: {tall}, wholeWords: {whole_words},
  textContent: Array({words_shown}).fill("word").join(" "),
  classList: {{ contains: () => true }},
  unclip() {{ log.push("unclip"); }},
  fillWhole() {{ log.push("fillWhole"); }},
}} }}]);
process.stdout.write(JSON.stringify(log));
"""
    return json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)


def test_a_trimmed_preview_that_fits_is_read_whole_when_the_whole_may_fit():
    # 55 of 60 words shown in three lines: the whole is about 65 px of an 80 px clamp.
    assert _run(55, 60) == ["fillWhole"]


def test_a_really_long_note_is_never_read_and_keeps_its_toggle():
    # 55 of 400 words: about 436 px, far past the clamp. No fetch, no unclip.
    assert _run(55, 400) == ["unobserve"]


def test_a_whole_note_that_fits_still_loses_its_toggle():
    assert _run(55, 0) == ["unclip"]


def test_a_tick_box_making_its_line_taller_is_not_a_hidden_line():
    # An imported packing list stood 91 px in an 88 px clamp with every word in view, and offered Show more.
    assert _run(8, 0, tall=63) == ["unclip"]
    assert _run(8, 0, tall=90) == []  # more than the one line a button would take


def test_the_card_hands_every_long_note_to_the_measurement():
    body = CARD
    assert "if (!entry.content_truncated) noteClampFit.observe(content);" not in body
    assert "content.wholeWords = entry.content_truncated ? entry.word_count : 0; noteClampFit.observe(content);" in body
    # The whole text, once read, is measured again, and so is a card folded back.
    assert body.count("noteClampRefit(content);") == 2
    assert "clipped = false; content.wholeWords = 0;" in body
