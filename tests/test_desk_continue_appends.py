"""L-documents-1542: Continue keeps the draft word for word. Qwen2.5-1.5B
reworded the settled draft in 2 of 3 runs when asked to return the complete
piece, so the model is asked for the new writing only and the app appends it.
Fake transport; real inference unverified (CLAUDE.md 4)."""

from __future__ import annotations

from tessellate.ai import drafter

DRAFT = "We are getting ready for the move on 14 March."


class _Manager:
    def chat_model(self) -> str:
        return "fake"


class _Client:
    def __init__(self, reply: str) -> None:
        self.reply = reply
        self.messages: list[dict] = []

    def is_running(self) -> bool:
        return True

    def chat(self, model, messages, **_):
        self.messages = messages
        return {"content": self.reply}

    def chat_stream(self, model, messages, mode=None, **_):
        self.messages = messages
        for i in range(0, len(self.reply), 7):
            yield {"content_delta": self.reply[i : i + 7]}


def _compose(reply: str) -> str:
    return drafter.compose("", DRAFT, _Manager(), _Client(reply), kind="continue")[0]


def _stream(reply: str) -> tuple[str, str]:
    events = list(drafter.compose_stream("", DRAFT, _Manager(), _Client(reply), kind="continue"))
    shown = "".join(e["text"] for e in events if e["type"] == "delta")
    return shown, events[-1]["draft"]


def test_the_prompt_asks_for_the_new_writing_only():
    system = drafter.build_messages("", DRAFT, kind="continue")[0]["content"]
    assert "only the new writing" in system.lower()
    assert "complete piece" not in system.lower()


def test_the_new_writing_is_appended_to_the_draft_unchanged():
    out = _compose("The boxes arrive on Friday.")
    assert out == DRAFT + "\n\nThe boxes arrive on Friday."


def test_a_reworded_draft_in_the_reply_cannot_replace_the_draft():
    out = _compose("We are well underway with the move on March 14th. The boxes arrive on Friday.")
    assert out.startswith(DRAFT)


def test_a_repeated_draft_is_not_written_twice():
    out = _compose(DRAFT + "\n\nThe boxes arrive on Friday.")
    assert out == DRAFT + "\n\nThe boxes arrive on Friday."


def test_a_draft_that_stops_mid_sentence_is_carried_on_with_a_space():
    out = drafter.compose("", "We packed the", _Manager(), _Client("kitchen first."), kind="continue")[0]
    assert out == "We packed the kitchen first."


def test_the_stream_shows_and_ends_with_the_draft_plus_the_new_writing():
    shown, final = _stream("The boxes arrive on Friday.")
    assert final == DRAFT + "\n\nThe boxes arrive on Friday."
    assert shown == final


def test_an_empty_reply_keeps_the_draft():
    assert _compose("") == DRAFT
    assert _stream("")[1] == DRAFT
