"""INBOX 1773: "Fold every branch", the twin of "Open every folded branch".

It is the level-1 fold (`wbMapFoldToLevel(1)`: one Undo step, saves only the
changed topics), reached from the same places as its twin: the View menu, Ctrl+K and its key (MINDMAP_PLAN 12.6)."""
from tests._app_js import frontend_text
from pathlib import Path

_REPO = Path(__file__).resolve().parent.parent


def _read(*parts):
    return (_REPO.joinpath(*parts)).read_text(encoding="utf-8")


def test_the_menu_carries_the_twin_with_the_twin_icon():
    html = _read("frontend", "index.html")
    row = html[html.index('id="wb-map-fold-all"') :].split("</button>")[0]
    assert "ph-arrows-in-line-vertical" in row and "Fold every branch" in row and "Alt+1" in row


def test_the_twin_is_the_level_one_fold_not_new_folding_code():
    wb = frontend_text("whiteboard.js")
    mp = frontend_text("whiteboard-map.js") + frontend_text("whiteboard-map-record.js")  # L-whiteboard-49: the Undo-recorded commands moved to whiteboard-map-record.js
    assert '$("wb-map-fold-all")?.addEventListener("click", () => wbMapFoldToLevel(1))' in wb
    assert "Fold every branch" in wb and "Fold every branch" in mp
    assert "function wbMapFoldAll" not in mp, "a property of the level fold, not a new global"
    assert "wbMapFoldToLevel.open = " in mp and "wbMapFoldToLevel.sync = " in mp
    assert "Every branch is already folded." in mp and "Folded ${" in mp


def test_enabled_only_when_it_would_change_something():
    mp = frontend_text("whiteboard-map.js") + frontend_text("whiteboard-map-record.js")  # L-whiteboard-49: the Undo-recorded commands moved to whiteboard-map-record.js
    sync = mp[mp.index("wbMapFoldToLevel.sync = ") :].split("\n};")[0]
    assert "wb-map-fold-all" in sync
    assert "wb-map-expand-all" in sync
    assert "el.disabled = !any" in sync, "one loop over both rows"
    wb = frontend_text("whiteboard.js")
    assert "wbMapFoldToLevel.sync()" in wb


def test_help_names_the_twin():
    tail = _read("src", "tessellate", "ai", "help_topics_core_tail.py")
    assert "fold every branch" in tail.lower()
