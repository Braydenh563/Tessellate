"""Source text: the last test only, since the names live in the browser's own storage, which no server test reads.

L-chat-422: Chat and Ask find a saved graph view by name. The page keeps each
view whole in its own browser and mirrors the names (`graph-view-names`); the
composer answers from those and the Open button applies the view."""

from __future__ import annotations

import json
from datetime import date

from tests.test_composer_kinds_382 import _on_the_eval_day, notebook  # noqa: F401


def _mirror(names: list[str]) -> None:
    from tessellate.core import deps

    config = deps.get_config()
    state = dict(config.get_preference("ui_state", {}) or {})
    state["graph-view-names"] = json.dumps(names)
    config.set_preference("ui_state", state)


def test_a_saved_view_is_found_by_name_and_opens(notebook):  # noqa: F811
    from tessellate.ai import composer_kinds

    _mirror(["Weekly review", "Harbor cluster"])
    out = composer_kinds.find(notebook, "find the graph view called harbor", date(2026, 11, 20))
    assert "Harbor cluster" in out[0]["delta"] and "Weekly" not in out[0]["delta"]
    assert out[1]["items"] == [{"kind": "graph_view", "id": 1, "title": "Harbor cluster"}]


def test_no_view_says_how_to_keep_one(notebook):  # noqa: F811
    from tessellate.ai import composer_kinds

    _mirror([])
    out = composer_kinds.find(notebook, "find my saved view weekly", date(2026, 11, 20))
    assert out[0]["delta"].startswith("No graph view is saved") and len(out) == 1


def test_the_agent_lists_the_same_names(notebook):  # noqa: F811
    from tessellate.ai import tools

    _mirror(["Weekly review"])
    got = tools.TOOLS["list_everything"].handler(notebook, {"kind": "graph_view"})
    assert [i["title"] for i in got["items"]] == ["Weekly review"]


def test_the_page_mirrors_the_names_only():
    from pathlib import Path

    root = Path(__file__).resolve().parent.parent / "frontend" / "js"
    assert 'prefs.set("graph-view-names"' in (root / "graph-search.js").read_text(encoding="utf-8")
    assert '"graph-view-names"' in (root / "ai-tools.js").read_text(encoding="utf-8")
