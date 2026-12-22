"""CHAT_PLAN B2 and B7 (INBOX 2026-11-05).

B2, the owner: "the way in which all the metadata and other stuff that
appears below all ask searches, chat messages, popup agent stuff needs to be
redesigne or rearranged better ... when they stack up below it gets a little
unprofessional". One answer foot for Ask, Chat and the popup agent: a row of
chips gathered from the parts each surface already draws, each opening its
part below on demand, the stats at the row's end, actions in the head.
Measured at 1440 on one fake answer (the sweep is in the remaining file):
Ask 298 to 64px, Chat 306 to 59, the popup agent 147 to 59.

B7, the owner: "there is no vertical spacing for these agent run elements":
the activity panel's Running now rows on the card's gap tokens.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from tests._app_js import frontend_text

ROOT = Path(__file__).resolve().parent.parent
#: The foot is its own closure, out of answer-kit.js into answer-foot.js (function size seed), which answer-kit.js fetches.
FOOT_FILE = (Path(__file__).resolve().parent.parent / "frontend/js/answer-foot.js").read_text(encoding="utf-8")
KIT = FOOT_FILE  # raw, so the closure body keeps the two-space indent these tests slice by
CSS = (ROOT / "frontend/css/answer-foot-lazy.css").read_text(encoding="utf-8")
POP = (ROOT / "frontend/css/popup-anatomy-lazy.css").read_text(encoding="utf-8")


def _body(text: str, opener: str) -> str:
    """A function inside the foot's closure, indented one level."""
    start = text.index(opener)
    return text[start : text.index("\n  }\n", start)]


def test_every_part_an_answer_draws_under_it_is_a_chip_in_the_row() -> None:
    parts = KIT[KIT.index("const ANSWER_FOOT_PARTS = [") :]
    parts = parts[: parts.index("\n  ];\n")]
    found = dict(re.findall(r'key: "(\w+)",\s*find: "([^"]+)"', parts))
    assert found == {
        "sources": ".chat-sources",
        "grounding": ".grounding-fold",
        "evidence": ".answer-evidence-toggle",
        "notes": ".from-notes-fold",
        "patterns": ".insight-line",
        "related": ".answer-related",
        #: By its holders, so `renderAskWhy` stays its one builder (B30).
        "why": ".why-trail > details, #ask-why > details",
    }


def test_the_row_is_watched_on_all_three_surfaces() -> None:
    for root in (
        'onSurface("notes", () => answerFootWatch($("ai-answer")?.parentElement));',
        'onSurface("chat", () => answerFootWatch($("chat-messages"), ".msg.assistant"));',
        'onSurface("palette", () => answerFootWatch($("command-palette-results"), ".msg.assistant"));',
    ):
        assert root in KIT, root


def test_a_chip_says_what_it_opens_and_one_part_is_open_at_a_time() -> None:
    gather = _body(KIT, "function answerFootGather(scope) {")
    assert 'button.setAttribute("aria-expanded", String(on));' in gather
    assert 'button.setAttribute("aria-controls"' in gather
    assert "part.hidden = !on;" in gather
    #: The stats line joins the row's end; it is not a row of its own.
    assert 'scope.querySelectorAll(".msg-meta")' in gather
    toggle = _body(KIT, "function answerFootToggle(scope, key) {")
    assert "scope.dataset.footOpen = key" in toggle and "delete scope.dataset.footOpen" in toggle


def test_the_foot_adds_no_names_to_the_shared_scope() -> None:
    """Nothing here is called from another file, so it is one closure."""
    #: The file is the closure now: one wrapper, ending the file, and nothing exported.
    assert FOOT_FILE.count("\n(() => {\n") == 1 and FOOT_FILE.rstrip().endswith("})();")
    assert "Object.assign(window" not in FOOT_FILE and "window." not in FOOT_FILE


def test_the_observer_cannot_hear_itself() -> None:
    """A class written again is a mutation, so the gather only adds the part
    class when it is missing, and mutations inside the row are skipped."""
    gather = _body(KIT, "function answerFootGather(scope) {")
    assert 'if (!part.classList.contains("answer-foot-part")) part.classList.add("answer-foot-part");' in gather
    watch = _body(KIT, "function answerFootWatch(root, scopes = null) {")
    assert 'node.closest(".answer-foot-bar")) continue;' in watch


def test_the_sheet_loads_with_the_kit_that_draws_the_row() -> None:
    """answer-kit.js is in every answer bundle (Ask, its history, Chat), so it
    loads the row's sheet itself; the boot scripts are at their gzip cap."""
    watch = KIT.index('onSurface("notes", () => answerFootWatch($("ai-answer")?.parentElement));')
    assert 'lazyScript("/css/answer-foot-lazy.css");' in KIT[watch - 200 : watch]


def test_the_row_and_an_open_part_are_on_the_spacing_tokens() -> None:
    bar = CSS[CSS.index(".answer-foot-bar {") :]
    bar = bar[: bar.index("}")]
    assert "gap: var(--space-2) var(--space-3);" in bar
    #: A group gap above the chips, the focus ring's room given back.
    assert "padding: var(--space-1);" in bar
    assert "margin: calc(var(--space-4) - var(--space-1)) calc(var(--space-1) * -1) calc(var(--space-1) * -1);" in bar
    assert ".answer-foot-part > summary," in CSS
    # One selector per kept part, so each is filed under its class (L342).
    assert ".answer-foot-bar ~ * :is(.answer-foot-part:not([hidden]))," in CSS
    assert ".answer-foot-bar ~ * :where(.answer-evidence):is(.answer-evidence, .answer-foot-part:not([hidden]))," in CSS


def test_the_row_is_one_row() -> None:
    """The row is one row while it fits (B2 review: Ask 54px for 4 chips at 1440).
    The owner's Windows window (INBOX 1733) showed "Mon 4:52 p" clipped: the
    stats line was a shrinking, overflow-hidden item, cut to nothing at 900 to
    1100. That intent moved: the time is never cut, so the row wraps and the
    stats line keeps its whole width, dropping to a second line at the end."""
    bar = CSS[CSS.index(".answer-foot-bar {") :]
    bar = bar[: bar.index("}")]
    assert "flex-wrap: wrap;" in bar and "flex-wrap: nowrap" not in bar
    assert ".answer-foot-bar > .answer-foot-chip {\n  flex: none;" in CSS
    meta = CSS[CSS.index(".answer-foot-bar > .msg-meta {") :]
    meta = meta[: meta.index("}")]
    assert "flex: 0 0 auto;" in meta and "overflow" not in meta and "min-width: 0" not in meta
    gather = _body(KIT, "function answerFootGather(scope) {")
    assert "kept.title = " in gather


def test_a_chip_is_made_once_and_kept() -> None:
    """The review of B2: every change while an answer streams rebuilt every
    chip, so a press whose mousedown and mouseup straddled a rebuild was lost.
    A chip is found again by its key; only a new one is made and wired.
    Its key is its group's since decision 22 (two chips, not seven)."""
    gather = _body(KIT, "function answerFootGather(scope) {")
    assert "let button = had.get(key);" in gather
    made = gather[gather.index("if (!button) {") : gather.index("const label = footGroupLabel")]
    assert 'addEventListener("click"' in made and gather.count("addEventListener") == 1
    #: The row is put together again only when its children differ.
    assert "want.every((el, index) => bar.children[index] === el)) return;" in gather


def test_the_foot_is_the_sources_then_one_evidence_chip() -> None:
    """UI_MODERNISATION decision 22 (L-ui-modernisation-298): the answer, one
    foot (sources), everything else behind one Evidence toggle. Measured at
    1440 on one fake Ask answer: 4 chips to 2, the row 70 to 36 px."""
    assert 'const FOOT_SOURCES = new Set(["sources", "grounding"]);' in KIT
    assert 'FOOT_SOURCES.has(spec.key) ? "sources" : "evidence"' in KIT
    assert "ph:list-checks Evidence" in KIT
    gather = _body(KIT, "function answerFootGather(scope) {")
    assert "const chips = groups.map(" in gather
    #: Several parts in one chip keep their own heads (and open or shut).
    assert 'part.classList.toggle("answer-foot-many", many)' in gather
    assert ".answer-foot-part.answer-foot-many > summary {\n  display: flex;" in CSS
    toggle = _body(KIT, "function answerFootToggle(scope, key) {")
    assert 'scope.dataset.footOpen === "evidence"' in toggle


def test_a_pattern_answered_is_not_still_to_check() -> None:
    """The review of B2: after Confirm the line read "Confirmed: ..." and the
    chip still said "1 pattern to check". A line still to check carries its
    verdict pair."""
    parts = KIT[KIT.index("const ANSWER_FOOT_PARTS = [") :]
    patterns = parts[parts.index('key: "patterns"') : parts.index('key: "related"')]
    assert 'line.querySelector(".insight-verdicts")' in patterns and "to check" in patterns


def test_an_answers_actions_are_in_its_head_row() -> None:
    """B2's "actions in the head", the review: the popup agent's row floated
    over the head's corner covered the byline and the first line at 390 with
    touch on. Chat and the popup agent put the row in the name row, in its
    flow, as Ask's column head does; a question's row stays under its bubble."""
    chat = frontend_text("chat-turn.js")
    reopened = (ROOT / "frontend/js/chat-list.js").read_text(encoding="utf-8")
    palette = (ROOT / "frontend/js/palette.js").read_text(encoding="utf-8")
    #: The failed turn's row, the stopped turn's row (L-chat-517, chat-turn-after.js) and the one list
    #: the live and reopened paths share: each in the head row.
    assert chat.count('(bubble.querySelector(":scope > .msg-role") || bubble).appendChild(') == 3
    shared = chat[chat.index("function assistantMessageActions(") :]
    shared = shared[: shared.index("\n}\n")]
    assert shared.rstrip().endswith('return (bubble.querySelector(":scope > .msg-role") || bubble).appendChild(row);')
    for text in (chat, reopened):
        assert "appendChild(\n    assistantMessageActions(" not in text and "appendChild(assistantMessageActions(" not in text
    assert "  assistantMessageActions({\n    bubble: handles.bubble," in reopened
    assert "agentLabel.appendChild(\n    chatMessageActions([" in palette and "actionRow" not in palette
    head = CSS[CSS.index(".msg-role > .msg-actions {") :]
    head = head[: head.index("}")]
    assert "position: static;" in head and "margin-inline-start: auto;" in head
    assert ".command-palette-results > .msg.assistant > .msg-actions" not in CSS


def test_running_now_rows_are_on_the_card_gaps() -> None:
    """B7: measured 11, 0 and 6px between the model line, a job's name row,
    its fold and its bar. The panel's redesign (the owner, 2026-12-22) took the
    cards away: a row's one gap is its summary's padding, its bar lies on the
    hairline and takes no room, and no row keeps a margin of its own."""
    runs = (ROOT / "frontend/css/agent-runs-lazy.css").read_text(encoding="utf-8")
    row = runs[runs.index(".activity-row > details > summary {") :]
    assert "padding: var(--space-2) var(--space-1);" in row[: row.index("}")]
    bar = runs[runs.index(".activity-bar-line {") :]
    bar = bar[: bar.index("}")]
    assert "position: absolute;" in bar and "margin: 0;" in bar
    assert "margin" not in runs[runs.index(".activity-row {") : runs.index(".activity-row > details {")]
    assert ".activity-running" not in POP, "the replaced card rules are gone, not layered under the new ones"


def test_an_opened_part_is_brought_into_view_with_its_row_above_it():
    """Runs the lifted function: at the foot of a chat the opened part was wholly below the pane (found at 390, 2026-12-22)."""
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    js = (ROOT / "frontend" / "js" / "answer-foot.js").read_text(encoding="utf-8")
    reveal = "function answerFootReveal(" + js.split("function answerFootReveal(")[1].split("\n  }\n")[0] + "\n}"
    script = f"""{reveal}
const seen = [], el = (name, boxes) => ({{ getClientRects: () => Array(boxes), scrollIntoView: (o) => seen.push([name, o.block]) }});
const parts = [el("shut", 0), el("sources", 1)];
answerFootReveal({{ querySelectorAll: () => parts, querySelector: () => el("row", 1) }});
answerFootReveal({{ querySelectorAll: () => [], querySelector: () => null }});
console.log(JSON.stringify(seen));"""
    out = subprocess.run([node, "-e", script], capture_output=True, text=True, timeout=30, check=True)
    assert json.loads(out.stdout) == [["sources", "nearest"], ["row", "nearest"]]
    toggle = js.split("function answerFootToggle(")[1].split("\n  }\n")[0]
    assert "if (scope.dataset.footOpen) answerFootReveal(scope);" in toggle
