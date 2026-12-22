"""What changed after an update can be found (L-general-4748): the Guide, Ctrl+K
and the notice after an update all lead to the list in Settings, About."""

from __future__ import annotations

import pytest
from tests._app_js import frontend_text

from tessellate.ai import help_chat


@pytest.mark.parametrize("asked", ["What is new in this version?", "what's new", "what changed", "whats new in tessellate", "release notes"])
def test_the_guide_answers_with_the_list_and_a_way_there(client, asked):
    answer = client.post("/help/ask", json={"question": asked}).json()
    assert answer["badges"][0].get("target") == "changelog-fold", answer["content"][:120]


def test_the_palette_the_notice_and_the_reveal_share_one_door():
    assert '"whats-new": { settings: "about", el: "changelog-fold"' in frontend_text("reveal-targets.js")
    assert 'reveal: "whats-new"' in frontend_text("palette-objects.js")
    assert 'revealFeature("whats-new")' in frontend_text("update-dialogs.js")
    assert sum(t["id"] == "whats-new" for t in help_chat.HELP_TOPICS) == 1


def test_the_list_starts_at_the_newest_change(client):
    """The file's own opening is about how it is kept; a union merge once put 21
    changes inside it, above the first version, where the list would drop them."""
    text = client.get("/changelog", params={"limit": 0}).json()["markdown"]
    head = text[: text.index("\n## ")]
    assert "\n- " not in head
    assert "Newest changes" in frontend_text("settings-pane-tools.js")
