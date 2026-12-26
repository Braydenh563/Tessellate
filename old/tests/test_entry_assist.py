"""The assist service, called directly (decision 55, L-world-class-632)."""

from __future__ import annotations

import pytest

from tessellate.entry import assist, manager


def _note(session, text: str):
    entry = manager.create_entry(session, text, category_name=manager.UNCATEGORISED)
    session.commit()
    return entry


def test_an_empty_draft_offers_no_tags(session):
    assert assist.draft_tags(session, "  ", [], "A title") == {"suggested_tags": [], "suggested_tag_reasons": {}}


def test_a_private_note_is_not_appended_to(session):
    entry = _note(session, "secret")
    entry.is_private = True
    with pytest.raises(assist.NeedsReadable):
        assist.add_context(session, entry, "more")


def test_nothing_to_improve_is_refused_before_any_model_is_asked():
    with pytest.raises(assist.NothingToImprove):
        assist.improve("   ", "proofread", None)
    with pytest.raises(assist.NothingToImprove):
        assist.improve("some text", "custom", " ")


def test_make_concise_works_with_no_model_and_says_who_did_it(app_state):
    out = assist.improve("I went in order to win.", "concise", None)
    assert (out["improved"], out["by"], out["truncated"]) == ("I went to win.", "composer", False)
    assert out["said"].startswith("Atlas cut 2 words")


class _Model:
    """A running model that fails the test if a word is sent to it."""

    def is_running(self):
        return True

    def chat(self, *_a, **_k):
        raise AssertionError("a private note's text was sent to the model")


def test_private_text_is_done_by_rule_and_never_sent_or_logged(app_state, monkeypatch, caplog):
    monkeypatch.setattr(assist.deps, "get_ollama", _Model)
    with caplog.at_level("DEBUG"):
        out = assist.improve("zebra zebra in order to win", "concise", None, private=True)
        assert out["improved"] == "zebra zebra to win" and out["by"] == "composer"
        assert assist.improve("we shoud go", "proofread", None, private=True)["by"] == "composer"
        for mode in ("rewrite", "custom"):
            with pytest.raises(assist.NeedsModel, match="private"):
                assist.improve("zebra secret", mode, "less formal", private=True)
    assert "zebra" not in caplog.text


def test_a_follow_up_is_done_by_rule_when_a_rule_can(app_state):
    out = assist.improve("I can't come. It's raining.", "custom", "more formal", follow_up=True)
    assert out["improved"] == "I cannot come. It is raining." and out["by"] == "composer"
    assert assist.improve("I went in order to win.", "custom", "make it shorter", follow_up=True)["improved"] == "I went to win."
    with pytest.raises(assist.NeedsModel):
        assist.improve("I can't come.", "custom", "keep my second sentence", follow_up=True)


def test_a_follow_up_with_a_model_gives_it_the_present_version_and_the_ask(app_state, monkeypatch):
    sent = []

    class Model:
        def is_running(self):
            return True

        def chat(self, _model, messages, **_k):
            sent.extend(messages)
            return {"content": "Shorter.", "thinking": None}

    monkeypatch.setattr(assist.deps, "get_ollama", Model)
    out = assist.improve("The present version.", "custom", "less formal", follow_up=True)
    assert out["improved"] == "Shorter." and "by" not in out
    assert "less formal" in sent[0]["content"] and sent[1]["content"] == "The present version."
    assert [m["role"] for m in sent] == ["system", "user"]


def test_a_follow_up_can_look_back_at_the_text_it_all_started_from(app_state, monkeypatch):
    """"Keep my second sentence" needs the sentence: the original is the turn
    before, the version on screen the reply, the ask the newest turn."""
    sent = []

    class Model:
        def is_running(self):
            return True

        def chat(self, _model, messages, **_k):
            sent.append(messages)
            return {"content": "Done.", "thinking": None}

    monkeypatch.setattr(assist.deps, "get_ollama", Model)
    assist.improve("A version.", "custom", "keep my second sentence", follow_up=True, first="What I wrote.")
    assert [(m["role"], m["content"]) for m in sent[0][1:]] == [
        ("user", "What I wrote."), ("assistant", "A version."), ("user", "keep my second sentence"),
    ]
    assist.improve("A version.", "rewrite", None, first="What I wrote.")
    assert "What I wrote." not in str(sent[1]), "only a follow-up looks back"
    assert assist.improve("A version.", "custom", "shorter", private=True, follow_up=True, first="What I wrote.")["by"] == "composer"
    assert len(sent) == 2, "private words reach no model, the first text included"


def test_a_follow_up_no_rule_can_do_says_which_ones_can(app_state):
    for private in (False, True):
        with pytest.raises(assist.NeedsModel) as refused:
            assist.improve("A version.", "custom", "translate it to French", private=private, follow_up=True)
        assert "shorter, plainer, more formal or bullets" in str(refused.value)
        assert ("private" in str(refused.value)) is private
        for ask in ("shorter", "plainer", "more formal", "bullets"):
            assert assist.improve("We can't really go, in order to rest.", "custom", ask, private=private, follow_up=True)["by"] == "composer"
