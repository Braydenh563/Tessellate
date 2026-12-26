"""The Ask header's "Use AI" control (INBOX 714, part 2; a chip since K6).

The owner, 2026-10-06, of the "AI | From your notes" segmented pill beside the
Ask title: "that ai/from your notes toggle looks out of place and i dont like
it, it doesnt feel modern and professional". Decision, taken: one compact
switch row labelled "Use AI" in the header's control group, built from the
app's pill-switch recipe (06-timeline-dialogs.css), on meaning an AI-composed
answer and off meaning From your notes. Only the control changed: the stored
choice (`ask-answer-from`, "ai" or "notes") and what the request carries are
the same, so INBOX 688's server tests stand.

These are the source halves; the heights and the centre line are the sweep's
(scratchpad/ui-sweeps/askuseai714.js).
"""

from __future__ import annotations

from tests._help_text import help_chat_text, help_more_text

import re
from pathlib import Path

from tests._css_paths import CSS_DIR
from tests._app_js import index_html_text, frontend_text
from tests._guide import guide

ROOT = Path(__file__).resolve().parents[1]
HTML = index_html_text()
COMPOSE = frontend_text("ask-compose.js")


def _css(name: str) -> str:
    return (CSS_DIR / name).read_text(encoding="utf-8")


def _ask_header() -> str:
    start = HTML.index('<section class="card" id="ask">')
    return HTML[start : HTML.index('id="ask-source-help"', start)]


def _controls() -> str:
    start = HTML.index('class="ask-controls"')
    return HTML[start : HTML.index('id="ask-btn"', start)]


def test_the_pill_is_gone_and_one_switch_stands_in_the_input_row():
    # K34 (2026-10-26): a compact pill switch beside the answer-length select,
    # neutral (unchecked, enabled) until the first model status lands.
    header = _ask_header()
    assert "ask-source-seg" not in header and "ask-use-ai" not in header
    controls = _controls()
    match = re.search(r'<label class="checkbox-label ask-ai-switch"[^>]*>(.*?)</label>', controls, re.S)
    assert match, "the control row has no AI switch label"
    inner = match.group(1)
    assert 'type="checkbox"' in inner and 'id="ask-use-ai"' in inner and 'role="switch"' in inner
    assert "disabled" not in inner and "checked" not in inner
    assert "<span>AI</span>" in inner
    assert controls.index('id="ask-use-ai"') < controls.index('id="ask-mode-select"')
    # The `?` follows the title it explains, before the actions (L-ui-modernisation-6953; was at the far end).
    assert header.index("<h2") < header.index('data-help-for="ask-source-help"') < header.index("dock-actions")


def test_the_help_popover_names_the_switch_and_says_what_off_means():
    start = HTML.index('id="ask-source-help"')
    popover = HTML[start : HTML.index("</div>", start)]
    #: What each side of the switch does is a row; the switch itself is in the Guide topic its link opens.
    assert "<b>On</b>" in popover and "<b>Off</b> The app joins sentences you wrote" in popover
    assert "AI switch" in guide("answers-from-notes")
    assert "AI | From your notes" not in popover


def test_the_switch_keeps_the_stored_choice_and_names_the_cause_when_no_model_runs():
    assert 'const ASK_ANSWER_FROM_KEY = "ask-answer-from";' in COMPOSE
    assert 'prefs.set(ASK_ANSWER_FROM_KEY, box.checked ? "ai" : "notes")' in COMPOSE
    assert 'prefs.get(ASK_ANSWER_FROM_KEY) === "notes" ? "notes" : "ai"' in COMPOSE
    assert "box.disabled = off;" in COMPOSE
    # Neutral until the first status: nothing is drawn before it lands.
    assert "if (!modelStatus) return;" in COMPOSE
    # The three causes, each from the status, the first with the server's URL.
    assert "is not answering" in COMPOSE and "s.base_url" in COMPOSE
    assert "has no models installed" in COMPOSE
    assert 'is not installed' in COMPOSE and "s.chat_model" in COMPOSE
    assert "data-answer-from" not in COMPOSE


def test_the_switch_wears_the_pill_switch_recipe_and_the_chip_rules_are_gone():
    forms = _css("01-forms-settings.css")
    #: The switch's own rules are lazy with ask-compose.js (boot CSS cap).
    assert "#ask-use-ai" not in forms and ".ask-ai-switch {" in _css("ask-compose-lazy.css")
    assert ".ask-use-ai" not in _css("06-timeline-dialogs.css")
    assert "#ask-use-ai" not in _css("10-responsive.css")
    assert ".ask-source-seg" not in _css("10-responsive.css")


def test_every_help_surface_names_the_switch():
    source = help_more_text()
    chat = help_chat_text()
    assert "Ask on the Notes tab has an AI switch beside its answer-length picker" in source
    assert "Notes tab, Ask, the AI switch" in source
    assert "Turn the AI switch off beside the answer length." in source
    assert "The AI switch " in chat
    for text in (source, chat):
        assert "AI and From your notes switch" not in text
        assert "AI, or From your notes" not in text
        assert "Use AI button" not in text


def test_the_switch_is_drawn_from_the_first_status_not_the_preload():
    # The owner, 2026-10-19: the switch was off in fact but drawn on until it
    # was clicked. The markup's "checked" stands only until ask-compose.js
    # loads, and that was a 3 s timer after boot; the status poll now loads it.
    status = frontend_text("status.js")
    assert 'ensureModule("askCompose");' in status
    assert status.index('"No model needed: Ask answers from your notes. Connect one for AI answers."') < status.index(
        'ensureModule("askCompose");'
    )


def test_the_switch_pill_leaves_room_round_its_content():
    """The owner, 2026-10-27 (INBOX 1411): "this pill is very tight to the
    content". The hover and focus fill is a pill; at 4px inline padding its
    round end touched the switch's track."""
    css = _css("ask-compose-lazy.css")
    rule = re.search(r"(?m)^\.ask-ai-switch \{([^}]*)\}", css).group(1)
    assert "padding-inline: var(--space-2) var(--space-3);" in rule
