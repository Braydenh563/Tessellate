"""L-chat-8506, the owner on an Ask answer: "also I dont like the look of the elsewhere in this notebook section".

Which links earn a place there (`entry/link_worth.py` holds the rule), in what order, and that the page draws them once,
the thing first and its reason whole under it."""

from __future__ import annotations

import json

import pytest

from tessellate.api import chat_related
from tessellate.core.database import Conversation, Document, EntryLink, Reminder
from tessellate.entry import link_worth, manager
from tests._clock import SUITE_NOW, pin_clock
from tests._js_run import JS, function, run
from tests.test_composer_foot_1466 import _asked

CSS = JS.parent / "css"


@pytest.fixture(autouse=True)
def _suite_clock(monkeypatch):
    pin_clock(monkeypatch, SUITE_NOW)


# --- the rule ---------------------------------------------------------------------


@pytest.mark.parametrize("reason", [
    "Sync conflicts under load are a launch risk",
    "What could move the launch date",
    "Both mention Sarah",
    "Both are about the Denver move",
    "Same project as Atlas",
    "Shared deadline on 14 March",
    "The third workstream",
    "Both dry at the same speed",
    "The flour it needs",
])
def test_a_reason_that_says_something_is_kept_whole(reason):
    assert link_worth.said(reason) == reason


@pytest.mark.parametrize("reason", [
    None, "", "Similar in meaning", "Both notes reference a student", "They share a topic", "Same subject", "Related ideas",
    "Both are about studying techniques and", "Both tagged harbor", "Shares the tag “harbor”", "Written the same day",
    "Both discuss the same person", "The two notes are connected", "What could move the launch da…", "A note about a project",
])
def test_a_reason_that_says_only_that_there_is_one_is_not(reason):
    assert link_worth.said(reason) == ""


def test_the_note_said_again_is_no_reason():
    assert link_worth.said("Launch metrics", "Launch metrics") == ""
    assert link_worth.said("Both mention Launch", "Launch metrics") == ""


def test_only_the_part_that_says_something_is_kept():
    assert link_worth.said("Written the same day; both mention Sarah") == "Both mention Sarah"


def test_a_line_about_a_thing_is_a_whole_sentence_that_names_it():
    text = "# Oven\nRye flour burns quickly here.\nHot."
    assert link_worth.line_about(text, "Rye flour", "Oven") == "Rye flour burns quickly here."
    assert link_worth.line_about("# Rye flour\nKeep it dry.", "Rye flour", "Rye flour") == "", "its own heading is no sentence"
    assert link_worth.line_about("Rye flour " + "and more words " * 20, "Rye flour") == "", "a paragraph is no line"


# --- which links, and in what order -------------------------------------------------

CITED = "# Kiln plan\nFire the kiln on Saturday at ten."


def _notebook(session, *links):
    """The cited note, and one note a link: (text, reason) or (text, reason, kind)."""
    cited = manager.create_entry(session, CITED)
    ids = []
    for text, reason, *kind in links:
        note = manager.create_entry(session, text)
        session.add(EntryLink(source_entry_id=note.id, target_entry_id=cited.id, reason=reason, link_type=kind[0] if kind else None))
        ids.append(note.id)
    session.commit()
    return cited.id, ids


def _rows(session, cited, **more):
    from tessellate.api import chat_cited

    return [(row["label"], row["reason"]) for row in chat_cited.linked_to(session, {cited}, **more)]


def test_three_at_most_and_none_when_none_says_anything(session):
    cited, _ = _notebook(session, *((f"# Glaze {n}\nBlue.", f"Glaze batch {n} is fired in this kiln") for n in range(5)))
    assert len(_rows(session, cited)) == chat_related.MOST == 3
    other, _ = _notebook(session, ("# Bowl\nTrimmed.", "Both notes reference a student"), ("# Mug\nCracked.", None))
    assert _rows(session, other) == []


def test_what_contradicts_comes_first_then_a_reason_then_a_sentence(session):
    cited, _ = _notebook(
        session,
        ("# Shelf\nThe Kiln plan needs two shelves.", None),
        ("# Clay\nWedge it.", "Clay has to be dry before the kiln is lit"),
        ("# Studio hours\nShut on Saturday.", None, "contradicts"),
    )
    assert _rows(session, cited) == [
        ("Studio hours", "Contradicts “Kiln plan”"),
        ("Clay", "Clay has to be dry before the kiln is lit"),
        ("Shelf", "“The Kiln plan needs two shelves.”"),
    ]


def test_a_reason_that_names_neither_note_says_which_it_goes_with(session):
    cited, _ = _notebook(session, ("# Bowls\nTrimmed.", "The third workstream"))
    assert _rows(session, cited) == [("Bowls", "Linked to “Kiln plan”: The third workstream")]


def test_the_one_that_speaks_to_the_question_goes_first(session):
    cited, _ = _notebook(session, ("# Cones\nCone six.", "Cones say when the kiln is hot"), ("# Shelves\nTwo.", "Shelves go into the kiln first"))
    assert _rows(session, cited, asked="what are the cones for")[0][0] == "Cones"
    assert _rows(session, cited, asked="which shelves do I need")[0][0] == "Shelves"


def test_a_note_already_on_the_page_is_not_elsewhere(session):
    cited, (clay,) = _notebook(session, ("# Clay\nWedge it.", "Clay has to be dry before the kiln is lit"))
    assert _rows(session, cited) and _rows(session, cited, shown=frozenset({clay})) == []


def test_beside_an_answer_from_several_notes_a_link_off_the_question_is_left_out(session):
    from tessellate.api import chat_cited

    kiln, _ = _notebook(session, ("# Clay\nWedge it.", "Clay has to be dry before the kiln is lit"))
    train = manager.create_entry(session, "# Porto\nThree days.")
    tram = manager.create_entry(session, "# Tram\nTickets.")
    session.add(EntryLink(source_entry_id=tram.id, target_entry_id=train.id, reason="The tram runs to Porto beach"))
    session.commit()
    rows = chat_cited.linked_to(session, {kiln, train.id}, asked="when do I light the kiln")
    assert [row["label"] for row in rows] == ["Clay"]


def test_the_answer_brings_them_with_their_reasons(client, session):
    _notebook(session, ("# Clay\nWedge it.", "It has to be dry before anything is lit"))
    out = _asked(client, "what is my kiln plan")
    (event,) = out["related"]
    assert [(row["label"], row["reason"]) for row in event["items"]] == [("Clay", "Linked to “Kiln plan”: It has to be dry before anything is lit")]


# --- nothing in the notes: what else holds the words ----------------------------------


def _elsewhere(session, question):
    from tessellate.api.chat_elsewhere import _related_elsewhere

    return [(row["kind"], row["label"], row["reason"]) for row in _related_elsewhere(session, question)]


def test_each_thing_says_the_line_it_holds_and_a_reminder_when_it_is_due(session):
    session.add_all([
        Document(title="Passport renewal", content="Bring two photos.\nForms for the visa office are downstairs."),
        Conversation(title="Travel", messages=json.dumps([{"role": "user", "content": "The visa took nine days last time."}])),
        Reminder(text="Post the visa form", due_at=SUITE_NOW),
    ])
    session.commit()
    found = _elsewhere(session, "where is my visa form")
    assert found[0][:2] == ("document", "Passport renewal") and found[0][2] == "“Forms for the visa office are downstairs.”"
    assert ("chat", "Travel", "“The visa took nine days last time.”") in found
    assert next(reason for kind, _, reason in found if kind == "reminder").startswith("Due ")


def test_the_best_match_leads_and_there_are_three_at_most(session):
    session.add_all(Document(title=f"Visa {n}", content="Stamped.") for n in range(4))
    session.add(Document(title="Old", content="The visa form is in the blue folder."))
    session.commit()
    found = _elsewhere(session, "where is my visa form")
    assert len(found) == 3 and found[0][1] == "Old"


def test_a_word_inside_another_word_or_one_of_three_is_no_match(session):
    session.add_all([Document(title="Startup", content="A smart part."), Document(title="Oven", content="The kiln is hot.")])
    session.commit()
    assert _elsewhere(session, "art") == []
    assert _elsewhere(session, "glaze shelf kiln") == []


# --- how it is drawn --------------------------------------------------------------------

DOM = """
const node = (tagName) => ({ tagName, children: [], dataset: {}, attrs: {}, on: {}, textContent: "",
  setAttribute(k, v) { this.attrs[k] = v; }, getAttribute(k) { return this.attrs[k]; }, addEventListener(k, f) { this.on[k] = f; },
  append(...all) { this.children.push(...all); }, appendChild(c) { this.children.push(c); return c; }, remove() { this.gone = true; },
  after(el) { const kids = this.parentElement.children, old = kids.indexOf(el); if (old >= 0) kids.splice(old, 1); kids.splice(kids.indexOf(this) + 1, 0, el); },
  scrollIntoView() { this.scrolled = true; } });
const document = { createElement: node };
"""


def test_the_page_draws_the_thing_first_and_its_reason_whole_under_it():
    items = [{"kind": "note", "id": 7, "label": "Clay", "reason": "Dry before the kiln is lit"}, {"kind": "document", "id": 9, "label": "Glaze", "reason": ""}]
    source = function("reply-kit.js", "renderRelatedElsewhere") + "\n" + function("connections.js", "connectionRowEl")
    stands = DOM + """const opened = []; const ensureModule = async () => {}; const thingKind = () => true; const thingIcon = (k) => `ph:${k}`;
        const categoryMark = () => ""; const openThing = (...a) => opened.push(a);"""
    got = run(source, stands, f"""
        const target = node("DIV"); await renderRelatedElsewhere(target, {json.dumps(items)}); renderRelatedElsewhere(target, []);
        const [box] = target.children, [head, rows] = box.children; rows.children[0].on.click();
        return {{ boxes: target.children.length, items: box.items.length, head: head.textContent, name: rows.attrs["aria-label"], opened,
          rows: rows.children.map((r) => r.children[1].children.map((c) => [c.className, c.textContent])) }};""")
    assert got == {
        "boxes": 1, "items": 2, "head": "Elsewhere in your notebook", "name": "Elsewhere in your notebook", "opened": [["note", 7]],
        "rows": [[["connection-row-title", "Clay"], ["connection-row-why", "Dry before the kiln is lit"]], [["connection-row-title", "Glaze"]]],
    }


def test_the_section_stands_in_the_open_and_gives_way_to_the_panel_beside_the_chat():
    """Inside the Evidence button a tester did not look for it: it is somewhere to go, not how the answer was made."""
    found = function("answer-foot.js", "answerFootFound")
    got = run(found, "const ANSWER_FOOT_PARTS = []; let beside; const ensureModule = { chatAside: { holds: () => beside } };", """
        const part = {}, scope = { querySelectorAll: () => [part] };
        return [undefined, true, false].map((held) => { beside = held; answerFootFound(scope); return part.hidden; });""")
    assert got == [False, True, False]
    css = (CSS / "answer-foot-lazy.css").read_text(encoding="utf-8")
    assert ".answer-related[hidden] {\n  display: none;" in css


def test_what_a_foot_button_opens_is_under_it_and_not_under_the_section():
    page = (JS.parent / "surfaces" / "notes.html").read_text(encoding="utf-8")
    assert page.index('id="ask-why"') < page.index('id="ask-answer-related"') < page.index('id="ask-followups"')


def test_a_chips_tooltip_names_its_parts_and_not_all_they_hold():
    got = run(function("answer-foot.js", "footPartTitle"), "const answerFootChipLabel = (spec) => spec.label();", """
        const patterns = { spec: { label: () => "ph:lightbulb 2 patterns to check" }, parts: [{ querySelector: () => null, textContent: "all it holds" }] };
        return [footPartTitle(patterns), footPartTitle({ spec: {}, parts: [{ querySelector: () => ({ textContent: " Why this answer " }) }] })];""")
    assert got == ["2 patterns to check", "Why this answer"]


def test_a_reason_is_never_cut_and_the_old_chips_are_gone():
    css = (CSS / "connections-lazy.css").read_text(encoding="utf-8")
    why = css[css.index(".connection-row-why {"):].split("}")[0]
    assert "ellipsis" not in why and "nowrap" not in why
    drawn = "".join(path.read_text(encoding="utf-8") for path in [*CSS.glob("*.css"), *JS.glob("*.js")])
    assert "answer-related-" not in drawn


def test_a_folds_button_stays_under_what_it_folds():
    """ "Show fewer" stood over the lines it folds. Two folded lines with one between, as an answer has them."""
    got = run(function("ask-digest.js", "digestMore"), DOM + "const setLabel = (el, words) => { el.textContent = words; };", """
        const answer = node("DIV");
        for (const words of ["Short answer.", "Glaze one.", "Kept.", "Glaze two.", "The end."]) {
          const p = node("P"); p.textContent = words; p.parentElement = answer; answer.children.push(p);
        }
        answer.querySelectorAll = () => answer.children.filter((c) => c.tagName === "P");
        digestMore(answer, { starts: ["Glaze"], label: "Show two more" });
        const order = () => answer.children.map((c) => (c.hidden ? "-" : "") + c.textContent);
        const shut = order(), button = answer.children.find((c) => c.className);
        button.on.click(); const open = order(); button.on.click();
        return { shut, open, again: order(), scrolled: button.scrolled };""")
    assert got["shut"] == ["Short answer.", "-Glaze one.", "Kept.", "-Glaze two.", "ph:caret-down Show two more", "The end."]
    assert got["open"] == ["Short answer.", "Glaze one.", "Kept.", "Glaze two.", "ph:caret-up Show fewer", "The end."]
    assert got["again"] == got["shut"] and got["scrolled"]


# --- a note's own page, and what is stored ------------------------------------------------


def test_a_notes_connections_carry_the_line_only_when_it_says_something(client, session):
    cited, (clay, bowl) = _notebook(session, ("# Clay\nWedge it.", "Clay has to be dry first"), ("# Bowl\nTrimmed.", "Both notes reference a student"))
    rows = {row["id"]: row["why"] for row in client.get(f"/entries/{cited}/connections").json()["incoming"]}
    assert rows == {clay: "Clay has to be dry first", bowl: ""}


def test_a_reason_is_stored_whole_or_not_at_all():
    from tessellate.ai import links

    long = "Both are about moving to Denver in March, the lease and the van that has to be booked before the end of the month"
    assert links._clean_reason(long) == "Both are about moving to Denver in March"
    assert links._clean_reason("The kiln " + "and the glaze " * 10) == ""
    assert links._is_vague_reason("Both notes reference a student") and not links._is_vague_reason("Both mention Sarah")


def test_a_reopened_chat_shows_the_rows_again_as_they_are_now(client, session):
    """The section was gone from a chat opened again (the second first-time tester)."""
    cited, linked, private = (manager.create_entry(session, text) for text in ("Harbor plan\nShips in May.", "Pricing\nThree tiers.", "Diary\nHush."))
    for other in (linked, private):
        session.add(EntryLink(source_entry_id=cited.id, target_entry_id=other.id, reason="Pricing sign-off is the third gate"))
    session.commit()
    chat = client.post("/conversations", json={
        "question": "When does Harbor ship?", "answer": "In May.", "sentence_grounding": [{"sentence": "In May.", "note_id": cited.id}],
        "related": [{"kind": "note", "id": linked.id, "label": "never kept"}, {"kind": "note", "id": private.id}],
    }).json()
    assert "never kept" not in session.get(Conversation, chat["id"]).messages
    private.is_private = True
    session.commit()
    rows = client.get(f"/conversations/{chat['id']}").json()["messages"][1]["related"]
    assert [row["id"] for row in rows] == [linked.id] and "third gate" in rows[0]["reason"] and rows[0]["label"] == "Pricing"


def test_a_reopened_answer_with_nothing_to_say_draws_no_section(client, session):
    chat = client.post("/conversations", json={"question": "Hi", "answer": "Hello."}).json()
    assert "related" not in client.get(f"/conversations/{chat['id']}").json()["messages"][1]


def test_the_page_saves_and_draws_them_again():
    assert "t.related = event.items.map(({ kind, id })" in (JS / "chat-turn-stream.js").read_text(encoding="utf-8")
    assert "related: t.related," in (JS / "chat-turn.js").read_text(encoding="utf-8")
    assert "drawSavedRelated(handles.groundingHolder, message.related)" in (JS / "chat-list.js").read_text(encoding="utf-8")
