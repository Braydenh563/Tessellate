"""L603: the interaction budgets (decision 54) are readable in the app, not only
in CI: Settings, About, Health has Speed budgets, whose Time it asks the live
route and shows each server share against its cap."""

from pathlib import Path

from tests._surface_assets import surface_text

ROOT = Path(__file__).resolve().parents[1]
JS = (ROOT / "frontend/js/settings-health.js").read_text(encoding="utf-8")


def test_settings_has_the_row_and_its_button():
    page = surface_text("settings")
    assert 'id="health-budgets-run"' in page and 'id="health-budgets"' in page
    assert "Speed budgets" in page


def test_the_button_asks_the_live_route_and_names_the_cap():
    assert '"/models/bench/budgets?live=true"' in JS
    assert "row.server_cap_ms" in JS and "row.live_within" in JS
    assert 'addEventListener("click", () => timeBudgets(timeIt))' in JS


def test_the_guide_knows_it():
    from tessellate.ai.help_topics_more import MORE_TOPICS as topics

    health = next(t for t in topics if t["id"] == "health")
    assert "Speed budgets" in health["body"] and "speed budgets" in health["keywords"]
