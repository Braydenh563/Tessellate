"""Source text: heights and long tasks are measured in a browser (the 4x CPU sweeps); this pins what made them.

L-ui-modernisation-384: Help and Tools panes fold, the palette's first key builds no Settings body."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def read(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


def test_help_groups_are_closed_folds_remembered_by_key():
    tools = read("frontend/js/settings-pane-tools.js")
    body = tools[tools.index("function helpGroupFold") :][:700]
    assert '"settings-fold help-group-fold"' in body
    assert "=== true" in body and "fold.dataset.foldKey = key" in body
    assert "parts.push(helpGroupFold(head, list, group.title))" in read("frontend/js/settings-find.js")
    # A search opens a group holding a hit; clearing puts it back.
    assert "fold.open = searching ? any" in read("frontend/js/settings-find.js")


def test_credits_and_tool_groups_start_shut_at_every_width():
    html = read("frontend/surfaces/settings.html")
    assert re.search(r'<details class="settings-group settings-fold" data-fold-key="help-credits" id="credits-fold">', html)
    panes = read("frontend/js/settings-controls-panes.js")
    assert "const shut = true;" in panes
    assert "function toolGroupOpen" in panes
    # A deep link, a reveal and Settings find open the group a tool sits in.
    for rel in ("frontend/js/settings.js", "frontend/js/settings-find.js", "frontend/js/reveal-targets.js"):
        assert "toolGroupOpen" in read(rel), rel


def test_meaning_ready_does_not_build_the_settings_body():
    js = read("frontend/js/settings-find.js")
    handler = js[js.index('addEventListener("meaning-ready"') :][:400]
    assert 'document.getElementById("settings-search")' in handler
    assert "$(" not in handler


def test_palette_feature_rows_are_cached_per_signature():
    js = read("frontend/js/app-palette.js")
    body = js[js.index("function paletteFeatureRows") :][:1600]
    assert "paletteGen.features" in body and "signature" in body


def test_panel_push_writes_the_root_only_when_a_value_moves():
    # Every Settings open wrote "0px" over an unset push to the root's inline style: a whole-page
    # restyle (53 to 75 ms over 675 elements at 4x CPU). 0 is the stylesheet's fallback, so it is unset.
    src = read("frontend/js/panel-movable.js")
    body = src[src.index("function panelPushSync") :][:1600]
    assert "root.style.getPropertyValue(name) === value) continue" in body
    assert 'px ? `${px}px` : ""' in body and "root.style.removeProperty(name)" in body
    #: The push button's aria-pressed went with the button (2026-12-22): the position menu reads the pref as it opens.
    assert "aria-pressed" not in body
    assert "var(--dock-push-left, 0px)" in read("frontend/css/panel-movable-lazy.css")


def test_palette_keys_match_in_their_own_task_and_draw_in_the_next_frame():
    # Matching and drawing 24 rows inside the key came to 49 to 123 ms per key at 4x CPU; split into a
    # ranking task and a frame, no key task passes 50 ms (median of 5 runs, six keys each).
    src = read("frontend/js/app-palette.js")
    wiring = src[src.index("let paletteRank = 0") :][:1200]
    assert "paletteRank = setTimeout(" in wiring and "paletteMatches(query)" in wiring
    # The frame is the shared loop's (prefs.js afterFrames; the wake-source ratchet holds this file at none of its own).
    assert "afterFrames(() => paletteFrame === frame && paletteRenderNow(ranked), 1)" in wiring
    assert "function renderPalette(query, matches = paletteMatches(query))" in src
    # An arrow before the frame draws what is typed first; Enter reads it through paletteShown.
    assert "if (paletteFrame || paletteRank) paletteRenderNow();" in src


def test_the_usage_answer_redraws_the_palette_only_when_it_moves_a_row():
    # An unchanged order redrew all 24 rows after the open (66 ms at 4x CPU).
    src = read("frontend/js/app-palette.js")
    late = src[src.index('apiJson("/usage/summary"') :][:900]
    assert "next.some((row, i) => row.label !== shown[i].label)) renderPalette(\"\", next)" in late
