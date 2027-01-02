"""Source text: the function is cut out of notes-sync.js and run in node, with the date set by hand.

Left open overnight, the app redraws what says "today" (roam 1226): the dashboard read "Tomorrow" beside a
reminder due that day, and "Today has seven notes" over yesterday's, until a tab was changed."""

from __future__ import annotations

import pytest
import shutil

from tests.test_wiki_rename_js import _function, _run

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs node")

PAGE = """
let today = "Sat Dec 26", tab = "dashboard", focus = { tagName: "BODY" }, token = "t", calls = 0, cleared = 0;
const RealDate = Date;
Date = function () { return { toDateString: () => today }; };
const document = { hidden: false, body: { dataset: {} }, get activeElement() { return focus; } };
Object.defineProperty(document.body.dataset, "tab", { get: () => tab });
const authToken = () => token;
const clearApiCache = () => { cleared++; };
const refreshActiveTab = () => { calls++; };
let again = 0, convs = 0;
const showLazyNotesSection = { again: () => { again++; } };
const loadConversationList = () => { convs++; };
const dayShown = { day: "Sat Dec 26", tabs: ["dashboard", "library", "reminders", "timeline"] };
"""


def _after(steps: str):
    source = _function("notes-sync.js", "followDayChange")
    return _run(f"{PAGE}\n{source}\n{steps}\nconsole.log(JSON.stringify([calls, cleared]));")


def test_nothing_happens_within_the_day():
    assert _after("followDayChange();") == [0, 0]


def test_a_new_day_redraws_once():
    assert _after('today = "Sun Dec 27"; followDayChange(); followDayChange();') == [1, 1]


TYPING = ['{ tagName: "TEXTAREA" }', '{ tagName: "INPUT", type: "search" }', '{ tagName: "DIV", isContentEditable: true }']


@pytest.mark.parametrize("state", ["document.hidden = true", *(f"focus = {el}" for el in TYPING), 'token = ""'])
def test_it_waits_while_hidden_typing_or_locked(state):
    waited = f'today = "Sun Dec 27"; {state}; followDayChange();'
    assert _after(waited) == [0, 0]
    assert _after(f'{waited} document.hidden = false; focus = {{ tagName: "BODY" }}; token = "t"; followDayChange();') == [1, 1]


@pytest.mark.parametrize("control", ['{ tagName: "INPUT", type: "checkbox" }', '{ tagName: "INPUT", type: "button" }', '{ tagName: "BUTTON" }'])
def test_a_focused_box_or_button_is_not_typing(control):
    assert _after(f'today = "Sun Dec 27"; focus = {control}; followDayChange();') == [1, 1]


def test_a_tab_with_nothing_dated_is_left_alone():
    assert _after('today = "Sun Dec 27"; tab = "documents"; followDayChange();') == [0, 1]


@pytest.mark.parametrize("shown, reread", [("notes", [1, 0]), ("chat", [0, 1])])
def test_goals_tasks_promises_and_the_chat_list_are_read_again(shown, reread):
    """Goals, Tasks and Promises (a Notes section each) and the chat list's day headings stayed on yesterday."""
    source = _function("notes-sync.js", "followDayChange")
    steps = f'today = "Sun Dec 27"; tab = "{shown}"; followDayChange();'
    assert _run(f"{PAGE}\n{source}\n{steps}\nconsole.log(JSON.stringify([again, convs]));") == reread
