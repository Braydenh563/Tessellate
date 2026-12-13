"""Source text: which pane fetches what is a call's place in a handler, which needs a browser to drive; the source pins it. L-general-161: opening Settings fetched `/changelog` (1,077,169 B) and `/help/topics` (146,085 B)
whichever pane showed. Measured (1280 px probe): open 48 requests to 46, none of the two; About fetches
the changelog, focusing the search box the topics. Source pins for where each call sits."""

from __future__ import annotations

from pathlib import Path

_JS = Path(__file__).resolve().parents[1] / "frontend" / "js"


def test_the_changelog_is_fetched_when_about_shows_not_on_every_open() -> None:
    tools = (_JS / "settings-pane-tools.js").read_text(encoding="utf-8")
    body = tools[tools.index("async function loadChangelog()") :]
    assert body.index('currentSettingsSection !== "about") return') < body.index('apiJson("/changelog')
    show = (_JS / "settings.js").read_text(encoding="utf-8")
    show = show[show.index("function showSettingsSection(") :]
    assert show.index("currentSettingsSection = name;") < show.index('window.loadChangelog?.()')


def test_the_warm_up_draws_the_help_topics_only_for_a_search_in_use() -> None:
    find = (_JS / "settings-find.js").read_text(encoding="utf-8")
    warm = find[find.index("function settingRowsWarm()") :]
    warm = warm[: warm.index("renderHelpTopics();")]
    assert 'document.activeElement?.id === "settings-search"' in warm
    assert "|| $(\"settings-search\")?.value) && topics" in warm
