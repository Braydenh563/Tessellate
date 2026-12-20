"""Source text: the markup and script are asserted as text, the live numbers are in the CHANGELOG line. L-ui-modernisation-603: the Reminders add area shows one entry, the plain-words field; the manual pickers sit in a closed "More options" fold that whatever fills or flags them opens first."""

from __future__ import annotations

import re

from pathlib import Path

from tests._app_js import app_js_text

ROOT = Path(__file__).resolve().parent.parent


def test_the_manual_pickers_sit_in_a_closed_fold_under_the_sentence_box():
    html = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    fold = re.search(r'<details class="reminder-more" id="reminder-more">(.*?)</details>\s*<p class="muted reminder-hint">', html, flags=re.S)
    assert fold, "the manual form is not inside details#reminder-more"
    body = fold.group(1)
    for ident in ("reminder-text", "reminder-date", "reminder-time", "reminder-priority", "reminder-recurring", "reminder-add", "reminder-due-nudge-down", "reminder-due-day-up"):
        assert f'id="{ident}"' in body, ident
    assert " open" not in html[html.index('id="reminder-more"') : html.index('id="reminder-more"') + 40]
    assert html.index('id="reminder-magic"') < html.index('id="reminder-more"')
    assert html.index('id="reminder-magic-add"') < html.index('id="reminder-more"')


def test_whatever_fills_or_flags_a_manual_field_opens_the_fold_first():
    js = app_js_text()
    assert "function revealReminderMore()" in js
    quick = (ROOT / "frontend" / "js" / "quickadd.js").read_text(encoding="utf-8")
    assert 'revealReminderMore();\n    const control' in quick
    popup = (ROOT / "frontend" / "js" / "graph-popup-more.js").read_text(encoding="utf-8")
    assert 'switchTab("reminders"); revealReminderMore();' in popup
