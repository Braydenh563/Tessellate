"""Source text: load order is a property of the scripts' text, and the failure needs one boot path (the phone
share target) to show. A surface hook runs at once when its surface is already built (`onSurface`, settings-body.js), so a hook made
at load may call only what earlier scripts define. status-bar.js's chat hook called three functions of the later
ai-tools.js, and the phone share target (sweep phoneshare, CI 2026-12-07) died there at boot."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "frontend" / "js"


def _hook_lines(name: str) -> list[str]:
    return [line for line in (JS / name).read_text().splitlines() if line.startswith('onSurface("chat"')]


def test_status_bar_chat_hook_calls_only_upwards() -> None:
    later = set(re.findall(r"^function (\w+)", (JS / "ai-tools.js").read_text(), re.M))
    called = {n for line in _hook_lines("status-bar.js") for n in re.findall(r"(\w+)\(", line)}
    assert not called & later, called & later


def test_ai_tools_hooks_its_own_chat_badge() -> None:
    hooked = " ".join(_hook_lines("ai-tools.js"))
    for name in ("renderChatActiveModelBadge", "syncFeatureModelSelects", "wireFeatureModelSelects"):
        assert f"{name}()" in hooked, name


def test_ai_tools_chat_hook_runs_after_its_consts() -> None:
    text = (ROOT / "frontend" / "js" / "ai-tools.js").read_text(encoding="utf-8")
    hook = text.index('onSurface("chat", () => { renderChatActiveModelBadge();')
    for const in ("const FEATURE_MODEL_SELECTS", "const LOOK_KEYS"):
        assert text.index(const) < hook, const
