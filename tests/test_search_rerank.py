"""Source text: the Settings switch is checked as markup (the row must exist in settings.html); the rest asserts behaviour.

L-chat-824: the helper model may re-rank a search's top hits, behind a Settings switch."""

from __future__ import annotations

from pathlib import Path

from tessellate.core import config as config_module
from tessellate.core import deps
from tessellate.search import rerank
from tessellate.search.engine import Hit

ROOT = Path(__file__).resolve().parents[1]


def _hits(n: int) -> list[Hit]:
    return [
        Hit(kind="entry", ref_id=i, source="entry", title=f"Note {i}", snippet=f"about {i}", scores={}, score=1 - i / 100)
        for i in range(1, n + 1)
    ]


class _Model:
    def __init__(self, content=None, fail=False, running=True):
        self.content, self.fail, self.running, self.calls = content, fail, running, []

    def is_running(self):
        return self.running

    def chat(self, model, messages, mode=None):
        self.calls.append((model, messages, mode))
        if self.fail:
            raise RuntimeError("down")
        return {"content": self.content}


def _ids(hits):
    return [h.ref_id for h in hits]


def test_off_by_default():
    assert config_module.DEFAULT_PREFERENCES["search_rerank_enabled"] is False


def test_a_confident_model_moves_its_pick_up_but_does_not_bury_the_rest():
    model = _Model("[5, 1, 2, 3, 4]")
    out = rerank.rerank(_hits(5), "q", "small", model)
    assert _ids(out)[0] in (5, 1)
    assert sorted(_ids(out)) == [1, 2, 3, 4, 5]
    assert model.calls[0][2] == "quick"


def test_the_blend_keeps_one_wrong_guess_from_burying_the_top_hit():
    out = rerank.rerank(_hits(10), "q", "m", _Model("[10, 9, 8, 7, 6, 5, 4, 3, 2, 1]"))
    assert 1 in _ids(out)[:6]


def test_hits_past_the_depth_stay_in_place():
    hits = _hits(25)
    out = rerank.rerank(hits, "q", "m", _Model("[" + ", ".join(str(n) for n in range(20, 0, -1)) + "]"))
    assert _ids(out)[20:] == [21, 22, 23, 24, 25]


def test_every_failure_returns_the_fused_order():
    for model in (_Model(fail=True), _Model(running=False), _Model("no list here"), _Model("[1]"), _Model("[99, 98]")):
        hits = _hits(6)
        assert rerank.rerank(hits, "q", "m", model) is hits


def test_parse_order_drops_repeats_and_out_of_range():
    assert rerank.parse_order("sure: [2, 2, 9, 1, 3]", 3) == [1, 0, 2]
    assert rerank.parse_order("[true]", 2) is None


def test_few_hits_are_not_worth_a_call():
    model = _Model("[2, 1]")
    hits = _hits(2)
    assert rerank.rerank(hits, "q", "m", model) is hits and not model.calls


def test_apply_reads_the_switch(app_state, monkeypatch):
    model = _Model("[3, 2, 1]")
    hits = _hits(3)
    assert rerank.apply(hits, "q") is hits  # default off
    config = deps.get_config()
    config.set_preference("search_rerank_enabled", True)
    try:
        monkeypatch.setattr(deps, "get_ollama", lambda: model)
        out = rerank.apply(hits, "q")
        assert model.calls and sorted(_ids(out)) == [1, 2, 3]
    finally:
        config.set_preference("search_rerank_enabled", False)


def test_preference_round_trips(client):
    assert client.get("/preferences").json()["search_rerank_enabled"] is False
    put = client.put("/preferences", json={"search_rerank_enabled": True})
    assert put.status_code == 200
    assert client.get("/preferences").json()["search_rerank_enabled"] is True
    client.put("/preferences", json={"search_rerank_enabled": False})


def test_settings_has_the_switch_with_help():
    html = (ROOT / "frontend/surfaces/settings.html").read_text()
    assert 'id="pref-search-rerank"' in html and 'data-help-for="search-rerank-help"' in html
    assert 'id="search-rerank-help"' in html


def test_engine_search_runs_the_rerank_pass_only_when_switched_on(session, monkeypatch):
    """L-chat-840: the engine's own `search` and `search_with_reach` call the seam (fake transport)."""
    from tessellate.entry import manager
    from tessellate.search import engine

    for text in ("kiln glaze firing notes", "kiln shelf loading notes", "kiln wash recipe notes"):
        manager.create_entry(session, text)
    session.commit()
    model = _Model("[3, 2, 1]")
    monkeypatch.setattr(deps, "get_ollama", lambda: model)
    assert engine.search(session, "kiln", ctx=None, hybrid=False) and not model.calls
    config = deps.get_config()
    config.set_preference("search_rerank_enabled", True)
    try:
        assert engine.search(session, "kiln", ctx=None, hybrid=False)
        assert len(model.calls) == 1
        engine.search_with_reach(session, "kiln", ctx=None, reach=50, hybrid=False)
        assert len(model.calls) == 2
    finally:
        config.set_preference("search_rerank_enabled", False)
