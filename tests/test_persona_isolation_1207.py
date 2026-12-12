"""Source text: the last test reads the edit modules as text, because its rule is that none of them reads a persona at all, which no single call can show; the others drive the routes.

Personas speak, they do not edit (the owner, 2026-12-07: "personas should
not affect autocorrect, document or other edits, or rewrites unless the user
requests them in a specific persona"; `ai/persona_scope.py`).

One test per path that writes text for the notebook, each with a persona
active whose prompt carries a marker no other text holds: the marker never
reaches the model, and the composer's reply to an edit ask is not dressed. A
request that names a persona gets that one.
"""

from __future__ import annotations

import pathlib
import re
from types import SimpleNamespace

import pytest

from tessellate.ai import greeting_voice as gv
from tessellate.ai import persona_scope as ps

MARK = "zorblaxian"
PIRATE = {"name": "Pirate", "prompt": f"You are a grumpy pirate captain, a {MARK} sea dog. Say arr."}
SRC = pathlib.Path(__file__).resolve().parents[1] / "src" / "tessellate"


class _Config:
    def __init__(self, **prefs) -> None:  # noqa: ANN003
        self.prefs = {"active_persona": "Pirate", "personas": [PIRATE], **prefs}

    def get_preference(self, key: str, default=None):  # noqa: ANN001, ANN201
        return self.prefs.get(key, default)


EDITS = [
    "rewrite this paragraph", "Can you fix the spelling in my bread note?", "please tidy up my note about Rome",
    "proofread this", "summarise this into a note", "add this to my shopping note", "write a note about the trip",
    "Make it shorter", "tag my note about bread as baking", "rename the note to Bread", "Rewrite this as a list.",
    "Could you rephrase my intro", "correct the grammar here", "translate this to French",
]
CHATS = [
    "what did I write about bread?", "how do I fix the spelling checker?", "tell me about Rome", "what tags do I have",
    "summary of my week?", "is the oven note correct?", "which notes mention pirates?", "who is Zorblax",
]


@pytest.mark.parametrize("ask", EDITS)
def test_an_edit_ask_takes_no_persona(ask: str) -> None:
    assert ps.is_edit(ask)
    assert ps.for_request(ask, "Pirate", _Config()) == (None, "")


@pytest.mark.parametrize("ask", CHATS)
def test_a_question_keeps_the_chat_persona(ask: str) -> None:
    assert not ps.is_edit(ask)
    prompt, name = ps.for_request(ask, "Pirate", _Config())
    assert MARK in prompt and name == "Pirate"


@pytest.mark.parametrize(
    ("ask", "name", "role"),
    [
        ("rewrite this as the pirate", "Pirate", "pirate"),
        ("rephrase it in a pirate's voice", "Pirate", "pirate"),
        ("fix the spelling, as the Pirate persona", "Pirate", "pirate"),
        ("Rewrite this like Gandalf would", "", "wizard"),
        ("rewrite this in the style of a noir detective", "", "detective"),
        ("rewrite this as a cranky sailor", "", "pirate"),
    ],
)
def test_an_edit_that_names_a_persona_takes_it(ask: str, name: str, role: str) -> None:
    """The explicit request: "rewrite this as the pirate" is written as the
    pirate, by its saved name or by a role the voice cues read."""
    config = _Config(active_persona="Atlas")
    prompt, who = ps.for_request(ask, "Atlas", config)
    assert who == name and prompt
    assert role in gv.voice_of(prompt, who).names


@pytest.mark.parametrize("ask", ["rewrite this as a list", "rewrite this as a poem", "rewrite this as soon as you can", "rewrite this as a formal letter"])
def test_a_form_is_not_a_persona(ask: str) -> None:
    assert ps.for_request(ask, "Pirate", _Config()) == (None, "")


#: From the review of 2026-12-12 (L-world-class-934): asks that read as edits
#: but write nothing, and edits the verb list missed.
NOT_EDITS = [
    "summarise my week", "summarize the meeting notes from Tuesday", "Fix my mood, tell me a joke", "tag, you're it",
    "title of the book Ana recommended", "translate 'hello' to French", "simplify: what's 3/6", "improve my running time ideas",
    "Make it rain jokes", "tidy up my desk reminder for Friday", "edit history of my bread note",
    "correct me if I'm wrong, did Sam call", "shorten the meeting with Sara?",
]
MORE_EDITS = [
    "could you make my bread note shorter", "polish my cover letter note", "I need you to clean up the Rome note",
    "please rewrite the intro", "put this in my journal note: walked 5 km", "can you reword that",
    "the intro is clunky, rewrite it", "rewrite it", "tidy my notes", "give it a better title",
    "could you make this sound better", "spruce up my bio note", "reword my bio note in a friendlier way",
    "change the title to Bread",
]


@pytest.mark.parametrize("ask", NOT_EDITS)
def test_an_ask_that_writes_nothing_keeps_the_persona(ask: str) -> None:
    assert not ps.is_edit(ask)


@pytest.mark.parametrize("ask", MORE_EDITS)
def test_an_edit_in_other_words_is_still_an_edit(ask: str) -> None:
    assert ps.is_edit(ask)


@pytest.mark.parametrize(
    ("ask", "who", "role"),
    [
        ("rewrite this as if you were a pirate", "a pirate", "pirate"),
        ("rewrite this, pirate style", "a pirate", "pirate"),
        ("pirate-ify this note", "a pirate", "pirate"),
        ("rewrite this in pirate speak", "a pirate", "pirate"),
        ("rewrite this as Yoda would say it", "Yoda", None),
        ("rewrite this as a professional", "a professional", None),
        ("rewrite this as a kid would", "a kid", None),
    ],
)
def test_a_named_role_is_parsed_cleanly(ask: str, who: str, role: str | None) -> None:
    #: No saved persona, so the role is read from the words, not matched to the saved Pirate.
    asked = ps.named(ask, _Config(active_persona="Atlas", personas=[]))
    assert asked is not None and asked.prompt == f"You are {who}. Speak as {who} would.", asked
    assert role is None or role in gv.voice_of(asked.prompt, asked.name).names


@pytest.mark.parametrize(
    "ask",
    [
        "rewrite this as a pirate map", "rewrite this as a wizard spell", "rewrite this as a mermaid diagram",
        "rewrite this as a flowchart", "rewrite this as a doctor's note", "rewrite this as a timeline",
        "rewrite this as a haiku", "rewrite this as a story for kids", "rewrite this as well", "tidy it like before",
    ],
)
def test_an_output_form_after_the_name_is_not_a_persona(ask: str) -> None:
    assert ps.named(ask, _Config(active_persona="Atlas")) is None


def test_personas_off_names_none() -> None:
    assert ps.for_request("rewrite this as the pirate", "Pirate", _Config(personas_off=True)) == (None, "")


def _composed(ask: str, persona: str = "Pirate", asked: bool = False) -> str:
    from tessellate.api import chat_service_composed as csc

    #: `bare` as `_StreamRequest` holds it: no brevity words asked, so the answer may be dressed (L-chat-420).
    req = SimpleNamespace(question=ask, history=[], bare="", body=SimpleNamespace(persona=persona, attempt=0, persona_asked=asked))
    return csc._in_persona(req, {"grounding": [1]}, "You wrote that the bread takes fifty minutes [1].", missed=False)


def test_the_composers_reply_to_an_edit_is_plain_and_a_named_one_is_dressed(app_state) -> None:  # noqa: ANN001
    """Chat with no model: a question is dressed in the persona's lines, an
    edit ask is not, and an edit in a named persona is."""
    from tessellate.core import deps

    deps.get_config().set_preference("personas", [PIRATE])
    body = "You wrote that the bread takes fifty minutes [1]."
    assert _composed("what did I write about bread?") != body
    assert _composed("tidy up my bread note") == body
    assert _composed("rewrite my bread note as the pirate", persona="Atlas") != body
    #: Regenerate as Pirate (the menu) is a request in that persona too.
    assert _composed("tidy up my bread note", asked=True) != body


def _save(client, text: str) -> dict:  # noqa: ANN001
    return client.post("/entries", json={"content": text}).json()


def _pirate_on(client) -> None:  # noqa: ANN001
    client.put("/preferences", json={"personas": [PIRATE], "active_persona": "Pirate"})


def _seen(fake_ollama, start: int) -> str:  # noqa: ANN001
    return " ".join(str(m.get("content", "")) for call in fake_ollama.chat_calls[start:] for m in call).lower()


def test_a_chat_edit_reaches_the_model_without_the_persona(ai_client, fake_ollama) -> None:  # noqa: ANN001
    """Chat with a model (the agent, skills, Ask, offline all read the turn's
    resolved prompt): the edit ask goes without the persona, a question and
    an edit in a named persona with it."""
    from tessellate.api.chat_request import _resolve_persona

    _save(ai_client, "a funny scarecrow joke about the bred")
    _pirate_on(ai_client)
    assert MARK not in (_resolve_persona("Pirate", None, "rewrite my scarecrow joke to be shorter") or "")
    assert MARK in _resolve_persona("Pirate", None, "rewrite my scarecrow joke as the pirate")
    assert MARK in _resolve_persona("Pirate", None, "any jokes?")
    start = len(fake_ollama.chat_calls)
    ai_client.post("/chat", json={"question": "proofread my scarecrow joke", "persona": "Pirate"})
    assert fake_ollama.chat_calls[start:] and MARK not in _seen(fake_ollama, start)
    start = len(fake_ollama.chat_calls)
    ai_client.post("/chat", json={"question": "any jokes?", "persona": "Pirate"})
    assert MARK in _seen(fake_ollama, start)
    start = len(fake_ollama.chat_calls)
    ai_client.post("/chat", json={"question": "proofread my scarecrow joke", "persona": "Pirate", "persona_asked": True})
    assert MARK in _seen(fake_ollama, start)


def _document(client) -> int:  # noqa: ANN001
    return client.post("/documents", json={"title": "D", "content": "The bred is good. It rises slow."}).json()["id"]


#: Every route that writes or fixes text for the notebook: (method path, body).
EDIT_ROUTES = [
    ("improve proofread", "/entries/improve", {"text": "teh bred is good", "mode": "proofread"}),
    ("improve rewrite", "/entries/improve", {"text": "teh bred is good", "mode": "rewrite"}),
    ("tags for a draft", "/entries/suggest-tags", {"content": "bread baking at home with sourdough"}),
    ("note title", "/entries/{entry}/generate-title", None),
    ("document rewrite", "/documents/{doc}/ai-edit", {"verb": "edit", "instruction": "make it shorter"}),
    ("document write", "/documents/{doc}/ai-edit", {"verb": "write", "instruction": "add a line on ovens"}),
    ("document remove", "/documents/{doc}/ai-edit", {"verb": "remove", "instruction": "the second sentence"}),
    ("document title", "/documents/{doc}/suggest-title", None),
    ("draft title", "/drafts/title", {"draft": "The bread rises slowly in a cold kitchen."}),
    ("reading edit", "/read/edit", {"op": "tighten", "text": "The bread is very very good and it rises."}),
    ("spelling", "/spelling/check", {"words": ["bred", "good"], "lang": "en"}),
    ("chat title", "/conversations/{chat}/retitle", None),
]


@pytest.mark.parametrize(("label", "path", "body"), EDIT_ROUTES, ids=[r[0] for r in EDIT_ROUTES])
def test_no_edit_route_carries_the_persona(ai_client, fake_ollama, label: str, path: str, body) -> None:  # noqa: ANN001
    """Autocorrect and spelling, prose fixes, document edits, titles and tags:
    with the pirate active, nothing sent to the model carries its prompt."""
    _pirate_on(ai_client)
    fake_ollama.librarian_reply = "Bread notes"
    ids = {"entry": _save(ai_client, "The bread rises slowly.")["id"], "doc": _document(ai_client)}
    ids["chat"] = ai_client.post("/conversations", json={"question": "where is the treasure?", "answer": "Here."}).json()["id"]
    start = len(fake_ollama.chat_calls)
    response = ai_client.post(path.format(**ids), json=body) if body is not None else ai_client.post(path.format(**ids))
    assert response.status_code < 500, (label, response.text)
    assert MARK not in _seen(fake_ollama, start), label
    assert MARK not in response.text.lower(), label


#: The modules behind the edit routes and the background tidy: none reads a persona.
EDIT_MODULES = [
    "api/routes_entries.py", "api/routes_documents.py", "api/routes_read.py", "api/routes_drafts.py",
    "api/routes_spelling.py", "api/routes_meetings.py", "api/routes_tidy.py", "api/routes_code_assist.py",
    "api/routes_document_story.py", "api/routes_map_suggest.py", "api/wb_boards.py", "api/routes_conversations.py",
    "ai/drafter.py", "entry/assist.py", "ai/meeting_summary.py", "ai/tagging.py", "ai/spelling.py", "ai/composer_tidy.py", "ai/janitor.py",
]


@pytest.mark.parametrize("module", EDIT_MODULES)
def test_the_edit_modules_never_read_a_persona(module: str) -> None:
    path = SRC / module
    if not path.exists():
        raise AssertionError(f"{module} moved: update the list")
    text = path.read_text(encoding="utf-8")
    assert not re.search(r"resolve_persona_prompt|active_persona|persona_prompt|dashboard_persona", text), module
