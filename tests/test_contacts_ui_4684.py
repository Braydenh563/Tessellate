"""Source text: the page's wiring runs in a browser, driven by hand; the answers are asserted by behaviour.

The contact sheet's add buttons, the birthday field and the .vcf menu (L-general-4684 to 4687)."""

from pathlib import Path

from tests._app_js import frontend_text
from tests.test_hunt_daily_contacts_1222 import JS


def test_details_and_fields_can_be_added_from_the_sheet():
    """L-general-8508: the two buttons under two empty parts are one, "Add a detail", with every kind in its menu."""
    page = frontend_text("contact-page.js")
    assert 'add.id = "contact-detail-add"' in page and '"ph:plus Add a detail"' in page
    assert "Object.entries(CONTACT_DETAIL_KINDS)" in page and '"ph:plus Something else"' in page
    for kind in ("phone:", "email:", "address:", "link:"):
        assert kind in page


def test_the_editor_keeps_a_birthday_as_a_date():
    #: Typed as it is said since L-general-8508, and still kept as a date: `tests/test_birthday_typed_8508.py` runs the reader.
    assert "birthday: born.read()" in JS and "payload.birthday === null" in JS
    assert "`/bin/contact/${page.id}/restore`" in JS  # Undo of a delete takes the row out of the bin, day and all


def test_a_save_can_be_undone():
    assert 'offerUndo(editing ? "Changed contact" : "Kept contact"' in JS


def test_the_contacts_menu_imports_with_a_preview_and_exports():
    html = frontend_text("surfaces/library.html")
    assert 'id="contacts-import-vcf"' in html and 'id="contacts-export-vcf"' in html
    vcf = frontend_text("contacts-vcf.js")
    for said in ('"/contacts/vcf/preview"', '"/contacts/vcf/import"', '"/contacts/export.vcf"', "offerUndo("):
        assert said in vcf or said in JS, said


def test_a_pressed_toast_stays_where_it_is():
    """At 390 a toast's Undo above a sheet jumped to the bottom on press: focus inside it dropped `is-above`. The one
    held at the top because it yields (touch) jumped the same way."""
    js = frontend_text("status.js")
    assert "const inToast = () => box?.contains(target);" in js
    assert 'if (inToast()) return matchMedia("(hover: none)").matches || box.classList.remove("is-yielding");' in js


def test_birthdays_are_read_by_the_calendar_the_dashboard_and_reminders():
    """L-general-4686: one reader (birthdays.js), three places."""
    assert '"/contacts/birthdays?' not in JS and "/contacts/birthdays?start=" in frontend_text("birthdays.js")
    assert "birthdays.between(first, last)" in frontend_text("timeline-cal-holidays.js")
    assert "timelineCal.birthdays[key]" in frontend_text("timeline-calendar.js")
    assert "birthdays.soon()" in frontend_text("dashboard-cards.js")
    assert "birthdays.soon(0)" in frontend_text("dashboard.js")
    assert "birthdays.onReminders(" in frontend_text("shell-reminders.js")


def test_the_welcome_card_can_bring_a_notebook_in():
    """L-general-4675."""
    js = frontend_text("onboarding.js")
    assert "Bring a notebook or backup in" in js and 'openSettingsModal("data", "import-memorymap")' in js


def test_calendar_has_a_door_by_name():
    """L-general-4683: no tab is renamed; Find anything has a Calendar row and the Timeline's switch says the word."""
    assert '"ph:calendar-blank Calendar"' in frontend_text("app-features.js")
    css = "".join(p.read_text(encoding="utf-8") for p in (Path(__file__).parents[1] / "frontend/css").glob("*.css"))
    assert ".timeline-view-seg > #timeline-view-calendar::after" in css
