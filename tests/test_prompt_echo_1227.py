"""A small model that reads out its instructions is not shown doing it (L-chat-8440). The replies are Qwen2.5 0.5B's own,
measured 2026-12-27 on a four-note notebook."""

from __future__ import annotations

import pytest

from tessellate.ai import fence, general_ask, librarian, prompt_echo
from tests.test_too_small_for_tools_8440 import SMALLEST, _events, _use

CLOCK = "Today, the current date and time on the app is 2026-12-27T03:03:00+00:00 (UTC)."
ROLE = "You're a librarian and you've been asked to identify what your notes are about."


@pytest.mark.parametrize(("said", "left"), [
    (CLOCK, ""),
    (f"{ROLE}\n\n- Work (2)\n- Travel (1)", "- Work (2)\n- Travel (1)"),
    ('The notes state that "Today is Sunday, and the next seven days are Mon 28 Dec, Tue 29 Dec." It ended in 1945.', "It ended in 1945."),
    ("Paris. The user asks something general, and none of their notes is about it.", "Paris."),
    ("Hi there! Do NOT list, summarise, or mention the user's notes unless they ask.", "Hi there!"),
])
def test_what_the_brief_says_is_taken_off_and_the_rest_stays(said, left):
    assert prompt_echo.without(said, "what should I do?") == left


@pytest.mark.parametrize("said", [
    "I am Atlas, the librarian of this notebook: warm, curious and a little witty.",
    "None of your notes say when the lease ends.\n\n1. Ask the landlord.\n2. Look in the blue folder.",
    "The next seven days are quiet, with only the dentist on Friday 1 January.",
    "```py\nprint('a.b')\n```\n\nIt prints a.b, version 3.12 or later.",
    "",
])
def test_an_answer_in_its_own_words_is_left_as_it_was(said):
    assert prompt_echo.without(said, "tell me") == said


def test_a_clock_asked_for_is_an_answer():
    said = "The current date and time is Sunday 27 December, 3:03."
    assert prompt_echo.without(said, "what is the date and time") == said


@pytest.fixture
def says(ai_client, fake_ollama, monkeypatch):
    """Ask as the chat does, with a model that replies `reply`; gives the text the bubble ends with and the prompts sent."""
    ai_client.post("/entries", json={"content": "Chase up the invoice from the plumber"})
    _use(ai_client, fake_ollama, SMALLEST)
    prompts: list[str] = []

    def ask(question: str, reply: str, **body) -> str:
        def stream(self, model, messages, *args, **kwargs):  # noqa: ANN001, ANN002, ANN003, ANN202
            prompts.append(messages[0]["content"])
            for word in reply.split(" "):
                yield {"content_delta": f"{word} "}
        monkeypatch.setattr(type(fake_ollama), "chat_stream", stream)
        text = ""
        for event in _events(ai_client, question, **body):
            if event.get("type") == "answer":
                text += event["delta"]
            elif event.get("type") == "answer_final":
                text = event["text"]
        return text

    ask.prompts = prompts
    return ask


@pytest.mark.parametrize("question", ["what is my notebook about?", "what should I do today?", "what did I write about the plumber?"])
@pytest.mark.parametrize("name", [SMALLEST, "qwen2.5:1.5b"])
def test_the_bubble_shows_the_apps_own_answer_when_the_reply_was_all_echo(says, ai_client, fake_ollama, question, name):
    _use(ai_client, fake_ollama, name)
    said = says(question, "As you mentioned, today is Sunday, and the current date and time is 2026-12-27T03:16:00+00:00.", use_tools=False)
    assert "current date and time" not in said and len(said) > 20 and "instructions" not in said, said


def test_the_smallest_model_is_not_asked_to_reword_what_the_app_worked_out(says, ai_client, fake_ollama):
    said = says("what should I do today?", "As indicated by the app's facts, today is a Sunday.")
    assert says.prompts == [] and "app's facts" not in said and said.strip(), said
    _use(ai_client, fake_ollama, "qwen2.5:1.5b")
    says("what should I do today?", "Nothing is dated today.", use_tools=False)
    assert says.prompts, "the next size up still words it"


def test_a_greeting_asked_for_is_the_answer(says):
    said = says("say hello in three words", "Hello!")
    assert said.startswith("Hello!"), said


def test_with_no_answer_of_the_apps_own_the_bubble_says_what_happened(says):
    said = says("who wrote Hamlet?", CLOCK)
    assert "repeated its instructions" in said and "2026-12-27T" not in said, said


def test_part_echo_keeps_the_answer(says):
    said = says("who wrote Hamlet?", f"William Shakespeare wrote it. {CLOCK}")
    assert said.startswith("William Shakespeare wrote it.") and "2026-12-27T" not in said, said


def test_the_blocking_route_says_no_brief_either(ai_client, says):
    says("who wrote Hamlet?", f"William Shakespeare wrote it. {CLOCK}")
    said = ai_client.post("/chat", json={"question": "who wrote Hamlet?"}).json()["ai_response"]
    assert said.startswith("William Shakespeare wrote it.") and "2026-12-27T" not in said, said


@pytest.mark.parametrize(("question", "week"), [("what is my notebook about?", False), ("what have I got on Friday?", True)])
def test_a_worked_fact_carries_the_week_only_when_the_question_names_a_day(question, week):
    system = librarian.build_facts_messages(question, "You have 4 notes.")[0]["content"]
    assert ("next seven days" in system) is week


def test_the_week_goes_with_notes_it_can_place():
    assert "next seven days" not in librarian.build_messages("who is Bo", [])[0]["content"]
    assert "next seven days" in librarian.build_messages("who is Bo", [{"id": 1, "content": "Bo is due Friday"}])[0]["content"]


@pytest.mark.parametrize("question", [
    "what year did ww2 end", "when did rome fall", "recommend a film for tonight", "suggest a quick dinner for this evening",
    "say hello in three words", "what's a good film to watch tonight", "give me a fun game for tomorrow",
])
def test_a_question_of_the_world_or_a_wish_for_tonight_is_anyones(question):
    assert general_ask.is_general(question)


@pytest.mark.parametrize("question", ["what did I plan for tonight", "what year did mum retire", "what film did we pick for tonight", "who is coming tonight", "what did mum say in her letter"])
def test_what_is_theirs_stays_with_the_notes(question):
    assert not general_ask.is_general(question)


@pytest.mark.parametrize("parts", [
    ["1. <<<data note>>\nPlanning meeting"], ["1. <<<da", "ta note>", ">", "\nPlan", "ning meeting"], ["1. <<<data note>>", ">\nPlanning meeting"],
])
def test_a_fence_marker_one_bracket_short_is_taken_out_too(parts):
    scrubber = fence.AnswerScrubber()
    assert "".join(scrubber.feed(p) for p in parts) + scrubber.flush() == "1. Planning meeting"
    assert scrubber.feed("so <<<end data>>") + scrubber.flush() == "so "


@pytest.mark.parametrize(("question", "general"), [
    ("how do I look after a cactus?", True), ("how do I look up a word in latin", True), ("how do I compare two files", True), ("how do I spend less on food", True),
    ("how do I look", False), ("how do I feel lately", False), ("how do I compare to last year", False), ("how do I spend my mornings", False),
])
def test_looking_after_a_thing_is_not_how_one_looks(question, general):
    """In an empty notebook "how do I look after a cactus?" was told there are no notes yet, though a model ran."""
    assert general_ask.is_general(question) is general
