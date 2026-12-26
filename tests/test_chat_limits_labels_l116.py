"""L-chat-116 (C14) and L-chat-117, L-chat-127 (C15, Build 3): with no model,
each thing the app cannot do says so with the step that fixes it, and every
composed bubble carries one meta event with no model named, which the page
draws as the badge (`replyBylineFacts`, tests/test_reply_cards.py)."""

import pytest

import tests._seed_r9_1109 as sd


@pytest.fixture
def ask(client, session, monkeypatch):
    sd.seed(session)
    sd.fix_clock(monkeypatch)
    return lambda q: sd.ask(client, q, notes_only=False)


@pytest.mark.parametrize(
    ("question", "line"),
    [
        ("search the web for kettles", "Web search is off"),
        #: "write me a poem" and "translate hello to french" are answered since 2026-12-26 (below); these are what still needs more.
        ("write me an essay about rivers", "The full prose needs a local model"),
        ("translate the ferry was late again to french", "Translate offline"),
        ("what is the weather", "The weather is not something this app knows by itself. Turn on web search in"),
    ],
)
def test_each_limit_is_named_with_its_step(ask, question, line):
    assert line in ask(question)["text"]


@pytest.mark.parametrize(("question", "said"), [("write me a poem", "\n"), ("translate hello to french", "bonjour")])
def test_what_rules_can_do_is_done_and_not_refused(ask, question, said):
    text = ask(question)["text"]
    assert said in text and "needs a model" not in text, text


@pytest.mark.parametrize("question", ["hello", "what is 2+2", "tell me a joke", "what did I write yesterday", "call me Sam", "write me a poem", "thanks"])
def test_every_composed_bubble_has_a_meta_event_and_no_model_name(ask, question):
    got = ask(question)
    metas = [e for e in got["events"] if e.get("type") == "meta"]
    #: One meta, plus the one rows meta (L-chat-962, 1100) an answer that links notes in its words carries: both unnamed.
    expected = 2 if "](#/notes/" in got["text"] else 1
    assert len(metas) == expected and not any(m.get("answered_by") for m in metas), metas
