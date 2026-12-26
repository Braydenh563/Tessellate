"""L-chat-382 to 388: edit history, every kind in a date range, the things
that are not notes counted and found, advice, the Guide in Chat, and units
and sums. Each reader is called directly on the anything-eval notebook
(`tests/_anything_eval.py`, 20 November 2026), and its English is checked
whole, so a wording slip fails here and not only in the eval's word match.
"""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from tests import _anything_eval as ev
from tests._clock import pin_clock

NOW = ev.NOW.replace(tzinfo=timezone.utc)


@pytest.fixture(scope="module")
def notebook(tmp_path_factory):
    from fastapi.testclient import TestClient

    from tessellate.core import deps
    from tests.fakes import FakeEmbeddingService, FakeOllama

    patch = pytest.MonkeyPatch()
    moment = {"now": ev.NOW}
    pin_clock(patch, lambda: moment["now"])
    folder = tmp_path_factory.mktemp("kinds-382")
    patch.setenv("TESSELLATE_PARSE_INLINE", "1")
    patch.setenv("TESSELLATE_RUN_DIR", str(folder / "run"))
    deps.reset_app_state()
    deps.init_app_state(data_dir=folder / "data")
    deps.override_ai(ollama=FakeOllama(running=False), embeddings=FakeEmbeddingService(available=False))
    from tessellate.api.app import create_app

    client = TestClient(create_app())
    session = deps.get_db().session()
    ev.build(client, session, moment)
    yield session
    session.close()
    deps.reset_app_state()
    patch.undo()


@pytest.fixture(autouse=True)
def _on_the_eval_day(monkeypatch):
    pin_clock(monkeypatch, ev.NOW)


def _plain(text: str) -> str:
    """The words as read: links and bold dropped."""
    import re

    return re.sub(r"\[\*\*(.+?)\*\*\]\([^)]*\)|\*\*(.+?)\*\*", lambda m: m.group(1) or m.group(2), text)


# L-chat-382: edit history ---------------------------------------------------


def test_a_board_edit_history_names_each_day(notebook):
    from tessellate.ai import composer_history

    said = composer_history.answer(notebook, "how many times and when did I edit the Harbor roadmap board", NOW)
    assert _plain(said) == (
        "You have changed the board Harbor roadmap three times since you made it on 6 November: "
        "on 6 November, 9 November and 13 November."
    )


def test_a_note_never_edited_says_so(notebook):
    from tessellate.ai import composer_history

    said = composer_history.answer(notebook, "how often do I edit my budget note", NOW)
    assert _plain(said) == "You have never edited the note Budget November since you made it on 16 November."


def test_count_and_what_was_added_in_one_question(notebook):
    from tessellate.ai import composer_history

    said = _plain(composer_history.answer(notebook, "how many times did I edit the Harbor launch plan and what did I add", NOW))
    assert said.splitlines() == [
        "You have edited the note Harbor launch plan twice since you made it on 2 October: on 5 November and 12 November.",
        "It gained these sentences:",
        "- Priya owns pricing.",
        "- Beta closes 1 December.",
    ]


def test_every_date_a_diagram_changed(notebook):
    from tessellate.ai import composer_history

    said = composer_history.answer(notebook, "list every date I changed the Signup flow diagram", NOW)
    assert _plain(said) == "You have edited the diagram Signup flow once since you made it on 8 November: on 13 November."


def test_a_question_about_content_is_not_an_edit_history(notebook):
    from tessellate.ai import composer_history

    assert composer_history.answer(notebook, "what is in the Harbor launch plan", NOW) is None


# L-chat-383: a date range across every kind -------------------------------------


def test_uploads_in_a_range_say_added_and_uploaded(notebook):
    from tessellate.ai import activity

    said = _plain(activity.answer("what images and files did I add between 1 and 20 November", notebook, NOW).text)
    assert said.splitlines() == [
        "Between 1 and 20 November you added two things:",
        "- Sun 15 Nov: added the image receipt.jpg.",
        "- Mon 9 Nov: uploaded the file harbor-contract.pdf.",
    ]


def test_made_and_edited_told_apart_across_kinds(notebook):
    from tessellate.ai import activity

    said = _plain(activity.answer("which boards and maps did I edit between 8 November and 14 November", notebook, NOW).text)
    assert said.splitlines()[0] == "Between 8 November and 14 November you edited one board twice:"
    assert "Kitchen plan" not in said and "Japan itinerary" not in said


def test_one_thing_edited_twice_is_counted_once():
    from tessellate.ai import activity

    day = datetime(2026, 11, 9, tzinfo=timezone.utc)
    rows = [(day, "edited", "board", "Harbor roadmap"), (day.replace(day=13), "edited", "board", "Harbor roadmap")]
    assert activity._summary(rows) == "edited one board twice"
    rows.append((day, "edited", "board", "Kitchen plan"))
    assert activity._summary(rows) == "edited two boards three times"


# L-chat-384: the inventory ------------------------------------------------------


def test_several_kinds_counted_in_one_line(notebook):
    from tessellate.ai import composer_kinds

    said = composer_kinds.inventory(notebook, "how many boards, maps, documents and images do I have", NOW.date())
    assert said == "You have two boards, two mind maps, four documents and two images."


def test_files_listed_with_their_dates(notebook):
    from tessellate.ai import composer_kinds

    said = _plain(composer_kinds.inventory(notebook, "list the files I uploaded with the date of each", NOW.date()))
    assert said == (
        "You have two files: harbor-contract.pdf (9 November, on the note Harbor launch plan) and "
        "tax-return-2025.xlsx (20 October, on the note Garden). You also have two images."
    )


def test_documents_made_in_a_month_with_dates(notebook):
    from tessellate.ai import composer_kinds

    said = _plain(composer_kinds.inventory(notebook, "which documents did I make in November and on what dates", NOW.date()))
    assert said == "You made two documents in November: Harbor press release (14 November) and Signup flow (8 November)."


def test_an_edit_range_is_left_to_the_recap(notebook):
    from tessellate.ai import composer_kinds

    assert composer_kinds.inventory(notebook, "which documents did I edit between 1 Nov and 15 Nov", NOW.date()) is None


def test_besides_notes(notebook):
    from tessellate.ai import composer_kinds

    assert composer_kinds.besides_notes(notebook) == (
        # The eval notebook keeps a voice memo since L-chat-402, so it is counted too.
        "Besides notes, you have two boards, two mind maps, four documents, two files, two images and one recording."
    )


# L-chat-385: finding things that are not notes -----------------------------------


def test_find_a_diagram_gives_an_open_card(notebook):
    from tessellate.ai import composer_kinds

    events = composer_kinds.find(notebook, "find the Signup flow diagram", NOW.date())
    assert _plain(events[0]["delta"]) == "I found one diagram: Signup flow."
    assert events[1]["panel"] == "open_items"
    assert [(i["kind"], i["title"]) for i in events[1]["items"]] == [("document", "Signup flow")]


def test_find_two_kinds_in_one_question(notebook):
    from tessellate.ai import composer_kinds

    events = composer_kinds.find(notebook, "find the diagram with confirm email and the board about Harbor", NOW.date())
    assert _plain(events[0]["delta"]) == "I found one diagram: Signup flow. I found one board: Harbor roadmap."
    assert [i["kind"] for i in events[1]["items"]] == ["document", "board"]


def test_find_an_image_by_its_text(notebook):
    from tessellate.ai import composer_kinds

    events = composer_kinds.find(notebook, "find the image with BUNNINGS on it", NOW.date())
    assert _plain(events[0]["delta"]) == "I found one image: receipt.jpg."
    assert events[1]["items"][0]["kind"] == "image"


def test_find_a_picture_draws_the_item_card_with_its_thumbnail(notebook):
    """L-chat-655: a found picture is the card lane EX built (src, no note), not an Open button."""
    from tessellate.ai import composer_kinds

    events = composer_kinds.find(notebook, "find the image with BUNNINGS on it", NOW.date())
    assert [e.get("panel") for e in events[1:]] == ["items"]
    card = events[1]["items"][0]
    assert (card["kind"], card["title"], card["src"], card["label"]) == ("image", "receipt.jpg", "/media/receipt-01.jpg", "Image")
    assert isinstance(card["library_id"], int) and "note_id" not in card


def test_find_a_file_draws_the_item_card_with_its_address(notebook):
    from tessellate.ai import composer_kinds

    events = composer_kinds.find(notebook, "find the pdf contract", NOW.date())
    assert [e.get("panel") for e in events[1:]] == ["items"]
    card = events[1]["items"][0]
    assert (card["kind"], card["title"], card["label"]) == ("file", "harbor-contract.pdf", "File")
    assert card["src"] == f"/files/{card['library_id']}"


def test_find_two_kinds_keeps_buttons_for_the_rest_and_cards_for_pictures_and_files(notebook):
    from tessellate.ai import composer_kinds

    events = composer_kinds.find(notebook, "find the diagram with confirm email and the image with BUNNINGS on it", NOW.date())
    panels = {e["panel"]: e["items"] for e in events[1:]}
    assert [i["kind"] for i in panels["open_items"]] == ["document"]
    assert [i["kind"] for i in panels["items"]] == ["image"]


def test_find_nothing_of_a_kind_says_where_to_look(notebook):
    from tessellate.ai import composer_kinds

    events = composer_kinds.find(notebook, "find the board about volcanoes", NOW.date())
    assert events == [{"type": "answer", "delta": "No board matches “volcanoes”. Find anything (Ctrl+P) searches every kind at once."}]


# L-chat-386 and 388: advice and a note's sums ------------------------------------------


def test_stale_since_a_month(notebook):
    from tessellate.ai import composer_advice

    said = _plain(composer_advice.answer(notebook, "which notes haven't I touched since August", NOW))
    assert said == (
        "These two notes have gone untouched since August, the longest first: "
        "Garden (last touched 1 August) and Sleep habits (last touched 20 August)."
    )


def test_stale_the_number_asked(notebook):
    from tessellate.ai import composer_advice

    said = _plain(composer_advice.answer(notebook, "which two notes have I neglected the longest", NOW))
    assert said == "These two notes have gone untouched the longest: Garden (last touched 1 August) and Sleep habits (last touched 20 August)."


def test_study_before_the_exam(notebook):
    from tessellate.ai import composer_advice

    said = _plain(composer_advice.answer(notebook, "what should I study before my exam", NOW))
    assert said == "Stats exam is on 24 November, in four days. Study this note, which shares the stats tag: Statistics lecture 1."


def test_a_notes_figures_summed_and_averaged(notebook):
    from tessellate.ai import composer_advice

    assert _plain(composer_advice.answer(notebook, "add up my November budget", NOW)) == (
        "The four figures in Budget November add up to 865 (650 + 140 + 45 + 30)."
    )
    assert _plain(composer_advice.answer(notebook, "what's the average of the figures in my Budget November note", NOW)) == (
        "The four figures in Budget November average 216.25 (865 over 4)."
    )


# L-chat-387: how-do-I questions answered from the Guide -------------------------------


def test_a_shortcut_question_is_answered_from_the_guide(notebook):
    from tessellate.ai import composer_guide

    said = composer_guide.answer(notebook, "what keyboard shortcut opens the command palette")
    assert said.startswith("Ctrl+K opens the command palette")  # a Mac sends that it is one, and reads ⌘K (test_shortcut_keys_guide.py)
    assert said.endswith("The Guide's The command palette topic has the rest.")


def test_a_how_do_i_about_the_notes_stays_with_the_notes(notebook):
    from tessellate.ai import composer_guide

    assert composer_guide.answer(notebook, "how do I bake banana bread") is None


# L-chat-388: units -----------------------------------------------------------------


@pytest.mark.parametrize(("asked", "said"), [
    ("convert 3 hours 20 minutes to minutes", "3 hours 20 minutes is 200 minutes."),
    ("what does 1.5 kg convert to in pounds", "1.5 kilograms is 3.31 pounds."),
    ("convert 5 feet 10 inches to cm", "5 feet 10 inches is 177.8 centimetres."),
    ("how many minutes is 2 hours and 15 minutes", "2 hours 15 minutes is 135 minutes."),
    ("convert 250 g to ounces and 175 degrees celsius to fahrenheit", "250 grams is 8.82 ounces. 175 °C is 347 °F."),
    ("what is 15% of (650 + 140 + 45 + 30)", "15 / 100 * (650 + 140 + 45 + 30) is 129.75."),
])
def test_compound_units_and_sums(asked, said):
    from tessellate.ai import utilities

    assert utilities.answer(asked, now=ev.NOW)[0][1] == said


def test_a_past_chat_hit_does_not_hide_the_thing_found(notebook, monkeypatch):
    """Ask's own turn is indexed as a chat, so Chat asking the same next saw a chat hit first and gave up."""
    from types import SimpleNamespace

    from tessellate.ai import composer_kinds
    from tessellate.search import engine

    hits = [SimpleNamespace(kind="chat", ref_id=1, title="find the receipt", source="chat"),
            SimpleNamespace(kind="file", ref_id=1, title="receipt.jpg", source="media")]
    monkeypatch.setattr(engine, "search", lambda *a, **k: hits)
    said = composer_kinds.find(notebook, "find the receipt from the hardware store", NOW.date())
    #: Lane P (owner 2026-12-13): every kind found is now a link the peek can open.
    assert said[0]["delta"] == "I found one image: [**receipt.jpg**](#/library/image/1)."
