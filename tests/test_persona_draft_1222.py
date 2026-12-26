"""Draft with Atlas in Settings, Personas (the owner, 2026-12-22: "option to generate a persona with atlas?"): a name and a voice from
a few words, into the form. The no-model half is judged by what it writes, not by whether it answers."""

import re

import pytest

from tessellate.ai.persona_draft import CLOSING, from_words
from tessellate.core.deadline import seconds_for
from tests._app_js import JS_DIR, index_html_text

REPLY = (
    "Name: Red Pen\nVoice: You are {ai_name}, an editor with a red pen. Cut the first weak word you find and say why. "
    "Lead with the biggest problem, never pad, and end with the sentence as you would print it."
)


def test_a_model_writes_the_name_and_the_voice(ai_client, fake_ollama) -> None:
    fake_ollama.librarian_reply = REPLY
    body = ai_client.post("/personas/draft", json={"words": "a blunt editor who hates adverbs"}).json()
    assert body["source"] == "model" and body["reason"] == ""
    assert body["name"] == "Red Pen"
    assert body["prompt"].startswith("You are {ai_name}, an editor with a red pen.")


def test_a_voice_written_without_its_label_is_kept(ai_client, fake_ollama) -> None:
    """What a real 7B answered for "a noir detective, short and dry": a good voice, thrown away for want of "Voice:"."""
    fake_ollama.librarian_reply = "You are {ai_name}, a noir detective. Keep descriptions short. Start by mentioning the weather, then ask a direct question."
    body = ai_client.post("/personas/draft", json={"words": "a noir detective, short and dry"}).json()
    assert body["source"] == "model" and body["name"] == "Noir detective"
    assert body["prompt"].startswith("You are {ai_name}, a noir detective.")
    named = ai_client.post("/personas/draft", json={"words": "someone who answers in three sentences"}).json()["name"]
    assert named == "Answers in three sentences"


def test_a_draft_saves_nothing(ai_client, fake_ollama) -> None:
    fake_ollama.librarian_reply = REPLY
    ai_client.post("/personas/draft", json={"words": "a blunt editor"})
    saved = ai_client.get("/preferences").json()
    assert not saved.get("personas")


def test_a_name_already_typed_is_kept(ai_client, fake_ollama) -> None:
    fake_ollama.librarian_reply = REPLY
    body = ai_client.post("/personas/draft", json={"words": "a blunt editor", "name": "Sub"}).json()
    assert body["name"] == "Sub"


@pytest.mark.parametrize("reply", ["", "Sure, I can help with that.", "Name: Ed\nVoice: Be blunt."])
def test_a_reply_that_is_no_persona_falls_back_to_the_words(ai_client, fake_ollama, reply: str) -> None:
    fake_ollama.librarian_reply = reply
    body = ai_client.post("/personas/draft", json={"words": "a blunt editor who hates adverbs"}).json()
    assert body["source"] == "words" and body["reason"]
    assert "a blunt editor who hates adverbs" in body["prompt"]


def test_no_model_still_drafts_and_says_so(client) -> None:
    response = client.post("/personas/draft", json={"words": "a blunt editor who hates adverbs"})
    body = response.json()
    assert response.status_code == 200
    assert (body["source"], body["name"], body["thin"]) == ("words", "Blunt editor", False)
    assert body["reason"] == "no model is connected"


def test_a_drafted_name_is_one_add_accepts(client) -> None:
    client.put("/preferences", json={"personas": [{"name": "Blunt editor", "prompt": "x"}]})
    body = client.post("/personas/draft", json={"words": "a blunt editor"}).json()
    assert body["name"] == "Blunt editor 2"


#: words, the name, how the prompt opens, and a piece of an instruction the words ask for ("" for none known)
WORDS = [
    ("a blunt editor who hates adverbs", "Blunt editor", "You are {ai_name}, a blunt editor who hates adverbs.", "Use no adverbs yourself"),
    ("kind and patient", "Kind and patient", "You are {ai_name}, kind and patient.", "Be warm"),
    ("talks like a pirate", "Pirate", "You are {ai_name}, who talks like a pirate.", "turns of phrase"),
    ("write like Hemingway", "Hemingway", "You are {ai_name}. Write like Hemingway.", ""),
    ("I want a strict teacher for physics", "Strict teacher", "You are {ai_name}, a strict teacher for physics.", "one step at a time"),
    ("Socratic tutor", "Socratic tutor", "You are {ai_name}, a Socratic tutor.", "Ask one good question"),
    ("NASA flight director, calm, brief", "NASA flight director", "You are {ai_name}, a NASA flight director, calm, brief.", "three sentences"),
    ("be a sarcastic butler!", "Sarcastic butler", "You are {ai_name}, a sarcastic butler.", "courteous"),
    ("someone who explains things simply", "Explains things simply", "You are {ai_name}, who explains things simply.", "short words"),
    ("a kind librarian. Swears by lists. Never uses jargon", "Kind librarian", "You are {ai_name}, a kind librarian. You swear by lists. Never use jargon.", "everyday word"),
    ("Coach", "Coach", "You are {ai_name}, a coach.", "concrete next step"),
]


@pytest.mark.parametrize(("words", "name", "opening", "asks"), WORDS)
def test_the_words_alone_make_a_persona_worth_editing(words: str, name: str, opening: str, asks: str) -> None:
    made = from_words(words, [])
    assert made["name"] == name
    assert made["prompt"].startswith(opening) and made["prompt"].endswith(CLOSING)
    assert asks in made["prompt"]
    assert made["thin"] is (asks == "")


def test_what_the_words_turn_down_is_not_asked_for() -> None:
    prompt = from_words("not too formal, never jokes", [])["prompt"]
    assert "courteous" not in prompt and "dry joke" not in prompt


def test_a_long_request_fits_the_saved_limits() -> None:
    made = from_words("a " + "very " * 55 + "long one", ["x"])
    assert len(made["name"]) <= 40 and len(made["prompt"]) <= 2000


def test_stop_reaches_the_model_for_both_drafts() -> None:
    """Only a route with a deadline has a flag that a closed request sets (core/deadline.py), so Stop needs the entry."""
    assert seconds_for("POST", "/personas/draft") and seconds_for("POST", "/templates/draft")


def test_one_helper_drafts_a_template_and_a_persona() -> None:
    source = (JS_DIR / "settings-drafts.js").read_text(encoding="utf-8")
    helper = source[source.index("function drafts(") : source.index('drafts("template-draft"')]
    for part in ("running.abort()", "signal: running.signal", "offerUndo(", "ph:stop-circle Stop"):
        assert part in helper, part
    assert 'drafts("persona-draft", {' in source


def test_the_form_asks_for_a_few_words_and_works_with_no_model() -> None:
    html = index_html_text()
    assert html.index('id="persona-words"') < html.index('id="persona-name"')
    button = re.search(r'<button id="persona-draft"[^>]*>.*?</button>', html, re.S).group(0)
    assert "Draft with Atlas" in button and "data-needs-model" not in button


def test_a_draft_goes_through_the_shared_helper() -> None:
    """DESIGN.md's recipe "Atlas writes into a form": every "Draft with Atlas" button in Settings is wired by `drafts()`, so each has
    Stop and Undo and none saves."""
    html = (JS_DIR.parent / "surfaces" / "settings.html").read_text(encoding="utf-8")
    buttons = re.findall(r'<button id="([^"]+)"(?:(?!</button>).)*?Draft with Atlas</button>', html, re.S)
    source = (JS_DIR / "settings-drafts.js").read_text(encoding="utf-8")
    assert set(buttons) >= {"template-draft", "persona-draft"}
    assert not [one for one in buttons if f'drafts("{one}", {{' not in source]


def test_a_draft_says_how_it_went_beside_its_button_and_aloud() -> None:
    """The audit of 2026-12-22: the line sat under Add persona, off the screen at 390 px, and no reader announced it."""
    html = (JS_DIR.parent / "surfaces" / "settings.html").read_text(encoding="utf-8")
    assert re.search(r'id="persona-draft".*?</button>\s*</div>\s*<p id="persona-draft-status" class="status" role="status">', html, re.S)
    for one in ("persona", "skill", "guide", "template"):
        assert f'<span id="{one}-status" class="status" role="status">' in html, one
