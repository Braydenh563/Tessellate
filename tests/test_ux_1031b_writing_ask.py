"""UX review 1031 (M8 to M12, L9 to L11): the Writing room's no-model copy,
its chips' state and diagram preview, and the Ask foot's announcement and hit
area. Measured in the app (a no-model server, 1440 and 390 wide); these hold
the source shape so a later edit cannot undo them quietly."""

from __future__ import annotations

import re
from pathlib import Path
from tests._js_scope import unwrapped
from tests._app_js import with_pieces, lazy_modules_source
from tests._app_js import frontend_text

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "frontend" / "js"
CSS = ROOT / "frontend" / "css"


def _js(name: str) -> str:
    return with_pieces(name)


def test_the_no_model_banner_and_help_name_only_the_modes_that_need_a_model():
    banner = frontend_text("status.js")
    assert "nothing can be drafted" not in banner
    assert "the rest writes by rule. Connect one for Carry on and Translate." in banner
    html = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    body = " ".join(html[html.index('id="draft-help-body"'):].split("</div>", 1)[0].split())
    assert "Drafting and Refine need a model" not in body
    assert "Carry on and Translate need one" in body and "Most kinds still work" in body


def test_a_chip_press_clears_the_line_left_by_the_last_one():
    """Moved to writing-desk.js with the chips (INBOX 1488); with no model the
    chips that need one are not drawn, so there is no "needs a model" line to
    leave, and the clear stays for the status a refused pass wrote."""
    desk = unwrapped(_js("writing-desk.js"))
    click = desk[desk.index("function renderDraftQuickstarts"):desk.index("function markDraftQuickstart")]
    assert 'setDraftStatus("");' in click and "needs a model" not in click
    assert 'setDraftStatus("");' in _js("wiring.js")[_js("wiring.js").index('if (id === "draft-kind")'):][:700]


def test_the_quick_start_chips_expose_their_state_and_include_the_diagram():
    desk = unwrapped(_js("writing-desk.js"))
    table = desk[desk.index("const DRAFT_QUICKSTARTS"):desk.index("];", desk.index("const DRAFT_QUICKSTARTS"))]
    assert 'kind: "diagram"' in table and 'label: "Make a diagram"' in table
    assert 'chip.setAttribute("aria-pressed", String(on));' in desk


def test_the_draft_is_announced_as_updated_only_when_it_changed():
    desk = unwrapped(_js("writing-desk.js"))
    assert 'if ($("draft-text").value !== draft) announce("The draft has been updated.");' in desk
    assert 'announce("The draft has been updated.");\n' not in desk.replace('!== draft) announce("The draft has been updated.");', "")


def test_a_diagram_pass_is_drawn_under_the_draft_with_the_shared_mermaid_recipe():
    desk = unwrapped(_js("writing-desk.js"))
    drawn = desk[desk.index("function drawDraftDiagram"):][:900]
    assert 'ensureModule("mermaid")' in drawn and "mermaidDrawIn(host)" in drawn
    assert "drawDraftDiagram();\n  saveDraftLocally();" in desk
    assert 'id="draft-diagram"' in (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    app = _js("app.js")
    assert 'writingDesk: ["/css/writing-desk-lazy.css", "/js/chat-agent-late.js", "/js/writing-desk.js"]' in lazy_modules_source()


def test_the_ask_answer_and_its_foot_are_announced_with_counts():
    ask = _js("ask-compose.js")  # askQuestion and announceAskFoot moved here (boot diet)
    assert "function announceAskFoot()" in ask
    # The chain runs after the answer frame (warm12-1101, audit 1031 AI9); the foot is still announced after the chips.
    assert 'CLIP_LIMITS.afterAnswer(() => ensureModule("askCompose").then(followups).catch(() => {}).then(announceAskFoot));' in ask
    body = ask[ask.index("function announceAskFoot"):].split("\n}\n")[0]
    for part in ("#ask-answer-related .answer-related-chip", "#ask-answer-sources .chat-source-card", "#ask-followups .chip-interactive", "Answer ready."):
        assert part in body


def test_the_ask_foot_chips_keep_their_hit_area_in_a_lazy_sheet_not_the_boot_ones():
    lazy = (CSS / "ask-compose-lazy.css").read_text(encoding="utf-8")
    assert re.search(r"\.answer-related-chip \{\s*overflow: visible;", lazy)
    coarse = lazy[lazy.index("@media (pointer: coarse)"):]
    #: L-chat-1656 grouped the related chips by reason: the row gap moved from `.answer-related` to each group's `.answer-related-chips`.
    assert ".answer-related-chips," in coarse and ".ask-followups" in coarse and "row-gap: calc(var(--target-min) - 1.5rem)" in coarse
    assert (CSS / "writing-desk-lazy.css").exists()
