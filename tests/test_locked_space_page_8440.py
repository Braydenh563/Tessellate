"""Source text: what a locked private space shows, and what a space switch reads again (L-general-8440).

Found by a first-time tester: a locked space read "0 notes" and "No goals or lists yet" as an empty one does,
and the Goals list stood unchanged after the space was switched, locked or unlocked. Driven in the running app
at 390 and 1280; this holds the wiring.
"""

from tests._app_js import frontend_text
from tests._js_scope import unwrapped

LAZY = unwrapped(frontend_text("js/private-spaces.js"))


def test_a_locked_space_shows_its_own_page_with_the_way_in():
    paint = LAZY.split("function paintShut() {", 1)[1].split("\n}\n", 1)[0]
    assert 'classList.toggle("space-shut", shut)' in paint and "is locked`" in paint
    assert 'smallButton("ph:lock-open Unlock", "Unlock private spaces", unlock, false)' in paint
    css = frontend_text("css/private-spaces-lazy.css")
    assert '.space-shut #app-main > [role="tabpanel"] {\n  display: none !important;' in css
    for name in ("async function enter() {", "async function reread() {"):
        assert "paintShut();" in LAZY.split(name, 1)[1].split("\n}\n", 1)[0], name


def test_a_lock_an_unlock_and_a_switch_read_the_notes_section_again():
    assert "showLazyNotesSection.again()" in LAZY.split("async function reread() {", 1)[1].split("\n}\n", 1)[0]
    swap = unwrapped(frontend_text("js/space-swap.js"))
    assert "showLazyNotesSection.again()" in swap.split("async function spaceDrawn(id) {", 1)[1].split("\n}\n", 1)[0]
    assert 'const NOTES_PANES = ["questions-list", "goals-list", "tasks-list", "promises-sides"];' in swap


def test_private_spaces_can_be_locked_from_the_space_menu():
    assert '"ph:lock-simple Lock private spaces"' in frontend_text("js/spaces-find.js")
    assert 'apiJson("/private-spaces/lock", { method: "POST" });' in LAZY.split("async function lock() {", 1)[1].split("\n}\n", 1)[0]


def test_an_offer_to_open_a_feature_names_its_icon():
    assert 'label: `ph:${icon || "compass"} Open ${text}`' in frontend_text("js/search.js")
