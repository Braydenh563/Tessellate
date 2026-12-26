"""Source text: listener counts per open are a wiring shape (one delegated listener instead of one per card or fold) that no DOM-free test can observe; the running count was measured in the browser.

L-ui-modernisation-206: Settings attaches no per-card and no per-fold listeners.

Model cards (16 x 6 listeners per open) and the 19 fold toggles were each wired
one by one when the body was built. The pane root now hears one `click`, and the
dialog one capture-phase `toggle` and one `click`, so the count does not grow
with the number of cards or folds.
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODELS = (ROOT / "frontend" / "js" / "settings-models.js").read_text(encoding="utf-8")
SETTINGS = (ROOT / "frontend" / "js" / "settings-sections.js").read_text(encoding="utf-8")  # wireSettingsFolds moved out of settings.js


def _body(source: str, name: str) -> str:
    start = source.index(f"function {name}(")
    nxt = source.index("\n  }\n" if source.startswith("  ", start - 2) else "\n}\n", start)
    return source[start:nxt]


def test_a_model_card_attaches_no_listener_and_builds_no_menu_until_pressed():
    card = _body(MODELS, "buildModelCard")
    assert "addEventListener" not in card
    assert "smallButton(" not in card, "a card's buttons go through modelAction, which the pane root hears"
    assert "kebabMenu(" not in card, "the ⋯ is a stub until its first press"
    assert "modelMenuStub(" in card and "modelAction(" in card


def test_one_click_on_the_models_pane_runs_a_card_action_or_builds_its_menu():
    assert len(re.findall(r"getElementById\(\"settings-models\"\)\?\.addEventListener\(\"click\"", MODELS)) == 1
    assert 'onSurface("settings", wireModelCards);' in MODELS
    wire = _body(MODELS, "wireModelCards")
    assert "modelActs.get(button)" in wire and "kebabMenu.fill(stub, modelMenuItems(" in wire
    assert "stopPropagation" in wire, "the stub's press must not reach a document outside-click closer"


def test_the_folds_share_one_toggle_and_one_help_listener():
    folds = _body(SETTINGS, "wireSettingsFolds")
    assert folds.count("addEventListener") == 2
    assert re.search(r"window\.addEventListener\(\"click\".*?\}, true\);", folds, re.S), "menus.js stops a ? press at document capture"
    assert re.search(r'addEventListener\("toggle",.*?\}, true\);', folds, re.S), "toggle does not bubble: capture"
    assert ".fold-help-wrap > .fold-help" in folds
    assert "fold.addEventListener" not in folds


def test_the_stub_opener_is_drawn_by_the_kebab_recipe_file():
    # The stub is `kebabMenu(null, label)` (was `kebabMenu.stub`, folded in to keep the boot gzip cap).
    assert "kebabMenu(null," in _body(MODELS, "modelMenuStub")
    kebab = _body((ROOT / "frontend" / "js" / "sheets-selects.js").read_text(encoding="utf-8"), "kebabMenu")
    # L-ui-modernisation-1367: the press handler and the menu are added by `kebabMenu.fill`, which a stub
    # skips and its owner calls on the first press, in place, so the opener keeps its node.
    assert '"ph:dots-three"' in kebab and 'ariaLabel, null);' in kebab, "a stub's opener has no press handler"
    assert "return items ? kebabMenu.fill(wrap, items, ariaLabel, anchor) : wrap;" in kebab, "a stub builds no menu"
    assert "kebabMenu.fill(stub," in MODELS and "stub.replaceWith" not in MODELS, "the model card's opener is filled in place"
