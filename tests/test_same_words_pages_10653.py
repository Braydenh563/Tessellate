"""The Library and the Timeline read a search from the server, as Find does, and count what it found (L-general-10653,
L-timeline-10650). The functions are run in node with the page's state set by hand; the wiring is source text."""

from __future__ import annotations

import json
import shutil
import subprocess

import pytest

from tests._app_js import frontend_text

node = pytest.mark.skipif(not shutil.which("node"), reason="needs node")


def _run(script: str):
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=60, check=False)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


def _piece(source: str, head: str, end: str = "\n};\n") -> str:
    at = source.index(head)
    return source[at : source.index(end, at) + len(end)]


def _library(state: str, ask: str):
    js = frontend_text("library-render.js")
    return _run(
        "const renderLibrary = {}, refreshLibraryServerSearch = {};\n"
        "let libraryPhrase = { q: '', ids: null, rest: '', words: null }, librarySemanticIds = null;\n"
        "let libraryServerQuery = '', libraryCounts = { note: 9 };\n"
        "let libraryItems = [\n"
        "  { kind: 'note', id: 1, title: 'Kettle', preview: '', serverMatch: 'boiler' },\n"
        "  { kind: 'note', id: 2, title: 'My boilerplate', preview: '', tags: ['meeting'] },\n"
        "  { kind: 'link', id: 3, title: 'Heat', preview: 'boiler parts' }];\n"
        + _piece(js, "renderLibrary.matching =")
        + _piece(js, "renderLibrary.found =")
        + state
        + f"\nconsole.log(JSON.stringify({ask}));"
    )


IDS = "renderLibrary.matching('boiler').map((i) => i.id)"


@node
def test_the_librarys_cards_are_the_servers_answer_and_nothing_more():
    """A note Find does not have was added by its title's letters, and one it has by its whole text was not listed."""
    assert _library("libraryServerQuery = 'Boiler';", IDS) == [1]


@node
def test_with_no_answer_the_librarys_own_words_are_read():
    assert _library("", IDS) == [2, 3]


@node
def test_a_phrase_and_the_meaning_search_keep_what_the_words_are_not_in():
    assert _library("libraryServerQuery = 'boiler'; librarySemanticIds = new Set([2]);", IDS) == [1, 2]
    assert _library("libraryServerQuery = 'boiler'; libraryPhrase = { q: 'boiler', ids: new Set([2]), rest: '' };", IDS) == [2]


@node
def test_the_chips_count_what_was_found_past_the_page_that_came():
    said = "libraryServerQuery = 'boiler'; refreshLibraryServerSearch.said = { found: { note: 4300 } };"
    assert _library(said, "renderLibrary.found('boiler')") == {"note": 4300}
    # A phrase chose the notes, so the server's count of the words is not the answer: the cards are.
    chosen = said + "libraryPhrase = { q: 'boiler', ids: new Set([2]), rest: '' };"
    assert _library(chosen, "renderLibrary.found('boiler')") == {"note": 1, "meeting": 1}
    # Without the server's count, the cards are counted: never the whole notebook, which only an empty box shows.
    uncounted = "libraryServerQuery = 'boiler'; refreshLibraryServerSearch.said = null;"
    assert _library(uncounted, "renderLibrary.found('boiler')") != {"note": 9}


@node
def test_what_a_page_leaves_out_is_said_with_its_name():
    js = frontend_text("things-in-find.js")
    got = _run(
        "const names = { reminder: ['reminder', 'reminders'], chat: ['chat', 'chats'] };\n"
        "const thingKind = (k) => names[k] && { one: names[k][0], many: names[k][1] };\n"
        "const nounCount = (n, one, many) => `${n} ${n === 1 ? one : many}`;\n"
        "const document = { createElement: () => ({ addEventListener(on, run) { this.run = run; } }) };\n"
        "const setLabel = (el, text) => { el.text = text; }; let opened; const openFinder = (words, { kind }) => { opened = [words, kind]; };\n"
        "const smallButton = (text, title, run) => ({ text, title, run });\n"
        + js
        + "const say = (...a) => { const b = thingKind.beside(a[0], { elsewhere: a[1] }, a[2])[0]; return b && [b.text.split(' ').slice(1).join(' '), b.title]; };\n"
        "const [read, press] = thingKind.beside('tae', { corrected: 'tea', elsewhere: { chat: 1 } }); press.run();\n"
        "const failed = thingKind.beside('tea', { retry: 1 });\n"
        "console.log(JSON.stringify([say('tea', { reminder: 5 }), say('tea', { chat: 1, reminder: 5 }, 9), say('tea', {}, 0),\n"
        "  say('', { chat: 1 }), say('tea', null, -3), opened, read.textContent, failed.map((n) => n.textContent || n.text)]));"
    )
    assert got[0][0] == "5 reminders in Find"
    assert got[1] == ["9 more in Find", "5 reminders, 1 chat, 3 from other days or hidden kinds"]
    assert got[2:5] == [None, None, None]
    # The button opens Find on the kind it names; a slip is read in Find's words; a search that got no answer says so.
    assert got[5:] == [["tae", "chat"], "Showing results for “tea”", ["The search did not finish", "ph:arrow-clockwise Try again"]]


def test_every_read_of_the_timeline_carries_the_words():
    """The feed, its later pages and the calendar: one of them left out would find other things for the same words."""
    js = frontend_text("timeline.js")
    query = _piece(js, "function timelineQuery() {", "\n}\n")
    assert "&q=${encodeURIComponent(words)}" in query
    assert js.count("`${timelineQuery()}&limit=") == 2
    assert "&q=${encodeURIComponent(words)}" in _piece(frontend_text("timeline-calendar.js"), "function timelineCalUrl(", "\n  }\n")
    # And the rows are not read for them a second time here, by their titles and snippets.
    assert "timeline-search" not in _piece(js, "function timelineVisibleRows(", "\n}\n")


def test_the_calendar_says_what_other_days_hold_and_keeps_its_own_count():
    """A month of 11 for a word in 163 things said nothing of the rest, and a phone's month said "7 of 102"."""
    js = frontend_text("timeline-calendar.js")
    assert "thingKind.beside(timelineQuery.words(), body, body.everywhere - body.total + past)" in js
    assert "head.prepend(back, on, title, ...(feed ? [feed] : []), ...(timelineCal.beside?.(past) || []));" in js
    draw = js.split("function timelineCalDraw(", 1)[1]
    assert draw.index("timelineBlocks.agenda(") < draw.index("timelineCountLine.write("), "the list under a phone's month counts itself"


@node
def test_the_library_keeps_what_the_answer_said_of_the_words():
    """It picked three of the answer's fields by name, so "Add a word to look for" was sent and never shown."""
    got = _run(
        "let libraryServerQuery = '', libraryItems = [], libraryBaseItems = []; const libraryKeyOf = (i) => i.id;\n"
        "const $ = () => ({ value: '-boiler' });\n"
        "const apiJson = async () => ({ items: [], found: {}, elsewhere: {}, corrected: null, notices: ['Add a word'] });\n"
        + _piece(frontend_text("library-cards.js"), "async function refreshLibraryServerSearch() {", "\n}\n")
        + "refreshLibraryServerSearch().then(() => console.log(JSON.stringify(refreshLibraryServerSearch.said)));"
    )
    assert got["notices"] == ["Add a word"] and "items" not in got


@node
def test_a_search_that_found_nothing_gives_its_reason_once_where_the_advice_goes():
    """On a phone the chips' row slides, and "Add a word to look for" was cut there above "Try fewer words"."""
    page = frontend_text("library-render.js")
    assert "renderLibrary.reason(query) || " in page
    assert "notices: renderLibrary.reason(query) ? [] : " in frontend_text("library-doc-types.js")
    reason = _piece(page, "renderLibrary.reason =")
    head = "const renderLibrary = {}, refreshLibraryServerSearch = { said: %s };\nlet libraryServerQuery = '-boiler';\n" + reason
    ask = "console.log(JSON.stringify([renderLibrary.reason('-boiler'), renderLibrary.reason('tea')]));"
    assert _run(head % "{ found: { note: 0 }, notices: ['A.', 'B.'] }" + ask) == ["A. B.", ""]
    assert _run(head % "{ found: { note: 2 }, notices: ['A.'] }" + ask) == ["", ""]
