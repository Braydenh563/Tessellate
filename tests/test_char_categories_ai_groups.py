"""Characterisation of routes_categories._ai_groups (complexity seed L-world-class-916): the fake model's reply is
parsed into groups the same way before and after the step helpers were split out."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from tessellate.api import routes_categories as rc


class _Ollama:
    def __init__(self, reply, running=True, boom=False):
        self.reply, self.running, self.boom, self.sent = reply, running, boom, []

    def is_running(self):
        return self.running

    def chat(self, model, messages, mode=None):
        self.sent.append(messages)
        if self.boom:
            raise RuntimeError("down")
        return self.reply


def _entries(n=6):
    return [SimpleNamespace(id=i, content=f"note {i}  text") for i in range(1, n + 1)]


@pytest.fixture
def run(monkeypatch):
    def go(reply, entries=None, **kw):
        ollama = _Ollama(reply, **kw)
        monkeypatch.setattr(rc.deps, "get_ollama", lambda: ollama)
        monkeypatch.setattr(rc.deps, "get_model_manager", lambda: SimpleNamespace(utility_model=lambda: "m"))
        monkeypatch.setattr(rc.manager_text, "readable_content", lambda e: e.content)
        found = rc._ai_groups(SimpleNamespace(name="Admin"), _entries() if entries is None else entries)
        return found, ollama

    return go


def test_off_or_empty_means_none(run):
    assert run({"content": "{}"}, running=False)[0] is None
    found, ollama = run({"content": "{}"}, entries=[])
    assert found is None and not ollama.sent


def test_a_model_failure_means_none(run):
    assert run(None, boom=True)[0] is None


def test_the_prompt_lists_each_note_on_one_line(run):
    _, ollama = run({"content": "x"})
    assert ollama.sent[0][1]["content"].splitlines()[0] == "1: note 1 text"
    assert "Admin" in ollama.sent[0][0]["content"]


@pytest.mark.parametrize(
    "reply",
    [None, "plain", {"content": ""}, {"content": "no json"}, {"content": "{bad json}"}, {"content": '{"groups": 3}'},
     {"content": "[1]"}, {"content": '{"other": []}'}],
)
def test_nonsense_means_none(run, reply):
    assert run(reply)[0] is None


def test_groups_are_cleaned(run):
    text = (
        'x {"groups": [5, {"name": " Money  bills ", "notes": [1, "2", 2, 99, "x", 1.5, null]},'
        ' {"name": "Dup", "notes": [1, 3]}, {"name": "", "notes": [4, 5]},'
        ' {"name": "T", "notes": [3, 4]}, {"name": "L", "notes": [6]}, {"notes": [5, 6]}, {"name": "N"}]} y'
    )
    found, _ = run({"content": text})
    assert found == [{"name": "Money bills", "entry_ids": [1, 2]}, {"name": "T", "entry_ids": [3, 4]}]


def test_the_name_is_cut_at_100_and_none_left_is_none(run):
    found, _ = run({"content": '{"groups": [{"name": "%s", "notes": [1, 2]}]}' % ("a" * 150)})
    assert len(found[0]["name"]) == 100
    assert run({"content": '{"groups": []}'})[0] is None


def test_only_the_shown_notes_count(run, monkeypatch):
    monkeypatch.setattr(rc, "SPLIT_MAX_NOTES", 3)
    found, ollama = run({"content": '{"groups": [{"name": "A", "notes": [1, 2, 3, 4]}]}'})
    assert found == [{"name": "A", "entry_ids": [1, 2, 3]}]
    assert len(ollama.sent[0][1]["content"].splitlines()) == 3
