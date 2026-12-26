"""Source text: the form is in the page and its script, which no Python test can drive.

L-general-1565: the reminder form and edit carry details, place, people and importance, and the help says so."""

from __future__ import annotations

from pathlib import Path

from tests._app_js import app_js_text
from tests._help_text import help_core_text

ROOT = Path(__file__).resolve().parents[1]
HTML = (ROOT / "frontend/index.html").read_text(encoding="utf-8")
EDIT = (ROOT / "frontend/js/reminder-edit.js").read_text(encoding="utf-8")


def test_the_compose_form_has_the_four_fields_outside_the_event_fold():
    fold = HTML.split('id="reminder-event-fields"', 1)[1].split("</div>", 1)[0]
    for ident in ("reminder-description", "reminder-location", "reminder-people", "reminder-importance"):
        assert f'id="{ident}"' in HTML
        assert ident not in fold


def test_add_sends_the_detail_for_a_plain_reminder_too():
    js = app_js_text()
    assert "detail: snoozeReminderTo.event.detail()" in js
    assert "...opts.detail, ...opts.event" in js


def test_the_edit_form_saves_them():
    for key in ("description: descriptionInput", "location: placeInput", "people: peopleOf(", "importance: importanceSelect"):
        assert key in EDIT


def test_the_help_names_them():
    assert "details, place, people and importance" in help_core_text()
    # A card is a sentence and four short rows since 2026-12-22 (docs/DESIGN.md, Words); the Guide says the rest.
