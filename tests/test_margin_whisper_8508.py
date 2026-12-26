"""The margin whisper (L-ui-modernisation-8508): the margin reader, on by itself,
says an earlier note only when it bears on the paragraph, and says why."""

from __future__ import annotations

import pytest

SLUGS = "# Slugs ate half the lettuce\n\nIt was the wet week again. Copper tape around the raised bed, water in the morning."
SOIL = "# Soil test results\n\npH 6.4 for the raised bed, low in potassium. Wood ash in autumn."
PARAGRAPH = "Half the lettuce gone again. Before spring I want the raised bed protected and the soil sorted"


def _note(client, text: str) -> int:
    response = client.post("/entries", json={"content": text, "category": "Home"})
    assert response.status_code == 201, response.text
    return response.json()["id"]


def _read(client, paragraph: str, **more) -> list[dict]:
    response = client.post("/editor/read", json={"paragraph": paragraph, **more})
    assert response.status_code == 200, response.text
    return response.json()["cards"]


def test_two_notes_on_the_same_subject_are_both_whispered(client):
    slugs, soil = _note(client, SLUGS), _note(client, SOIL)
    _note(client, "The bus timetable changes in June.")
    assert {c["source_entry_id"] for c in _read(client, PARAGRAPH)} == {slugs, soil}


def test_a_whisper_says_what_the_note_adds_and_which_words_they_share(client):
    _note(client, SOIL)
    card = _read(client, PARAGRAPH)[0]
    assert card["source_title"] == "Soil test results"
    #: Not the title said again: the sentence under it.
    assert card["source_text"].startswith("pH 6.4 for the raised bed")
    assert "raised" in card["reason"] and "bed" in card["reason"]


@pytest.mark.parametrize("paragraph", [
    "Dinner was nice and the weather was better than expected, so we went for a walk.",
    "I have to send the thing before the end of the month and then get it checked.",
])
def test_everyday_words_in_common_are_not_a_whisper(client, paragraph):
    for place in ("archive", "library", "lab"):
        _note(client, f"The canal lock at the {place} went better than expected.")
        _note(client, f"The passport form at the {place} needs doing before the end of the month.")
    assert _read(client, paragraph) == []


def test_one_shared_word_whispers_only_from_a_title(client):
    titled = _note(client, SLUGS)
    _note(client, "Ordered new boots. The shop also had slugs of brass in a jar.")
    assert [c["source_entry_id"] for c in _read(client, "The slugs are back this year.")] == [titled]


def test_a_long_paragraph_still_finds_the_note_it_is_about(client):
    blight = _note(client, "Tomato blight came in the wet August. Next year keep the leaves dry and grow Crimson Crush.")
    paragraph = (
        "We spent the whole afternoon talking about how the project might go. Nobody agreed on the plan, and the budget came up "
        "again. In the end we said we would try to grow tomatoes against the south wall, though blight is a worry, and that "
        "somebody should measure everything before we order anything."
    )
    assert blight in [c.get("source_entry_id") for c in _read(client, paragraph)]


@pytest.mark.usefixtures("open_vault")
def test_a_private_or_binned_note_is_never_whispered(client):
    private, binned, plain = (_note(client, SLUGS) for _ in range(3))
    assert client.post(f"/entries/{private}/privacy", json={"private": True}).status_code == 200
    assert client.delete(f"/entries/{binned}").status_code < 300
    assert [c["source_entry_id"] for c in _read(client, PARAGRAPH)] == [plain]


def test_a_note_the_paragraph_already_links_is_not_whispered(client):
    _note(client, SLUGS)
    soil = _note(client, SOIL)
    assert [c["source_entry_id"] for c in _read(client, PARAGRAPH + ". See [[Slugs ate half the lettuce]].")] == [soil]


@pytest.mark.usefixtures("open_vault")
def test_a_private_note_being_written_is_never_shown_to_a_model(ai_client, fake_ollama):
    _note(ai_client, SLUGS)
    mine = _note(ai_client, "Mine: the raised bed and the lettuce.")
    assert ai_client.post(f"/entries/{mine}/privacy", json={"private": True}).status_code == 200
    body = ai_client.post("/editor/read", json={"paragraph": PARAGRAPH, "entry_id": mine, "judge": True}).json()
    assert body["cards"] and body["judged"] is False
