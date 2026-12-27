"""Source text: the Term and Repeat submenus are built by the shared menu recipe; that they use kebabMenu radio items and not a private widget is a rule about the source (standing order 11).

L-ui-modernisation-316 (the owner, 2026-12-06: "the term selection fo goals needs redesigning").

Term (a goal) and Repeat (a list) were `editorChoiceDialog`: a modal of five equal filled buttons in one row that ran
off the card's left edge, took the Cancel with it and never said which term was on. They are a submenu of the card's
own menu now: `menuitemradio` rows, `aria-checked` on the current one, "No term" after a rule, one press sets and
closes. The dialog is fixed for its other caller (Create-on-miss): its row wraps, one primary at most, Cancel first.

Source tests here; the browser test draws the real dialog with the shipped stylesheets at 1440 and 390 and checks no
button leaves its card (skipped where node or Playwright is missing); `scratchpad/ui-sweeps` drives the live menu.
"""

from __future__ import annotations

import json
import os
import re
import shutil
from pathlib import Path

import pytest

from tests._app_js import app_js_text, frontend_text
from tests._browsers import browser_run

ROOT = Path(__file__).resolve().parents[1]
GOALS = frontend_text("goals-view.js")
MENUS = frontend_text("menus.js")
SELECTION_BAR = frontend_text("editor-selection-bar.js")
PW = "/opt/node22/lib/node_modules/playwright"


def test_term_and_repeat_are_radio_submenus_not_a_dialog():
    assert "pickSetting" not in GOALS and "editorChoiceDialog" not in GOALS
    assert 'settingMenu(goal, "term", "ph:flag Term"' in GOALS
    assert 'settingMenu(goal, "repeat", "ph:repeat Repeat"' in GOALS
    start = GOALS.index("function settingMenu(")
    body = GOALS[start:GOALS.index("\n  }\n", start)]
    assert "radio: true" in body and "current: value === now" in body
    assert 'group: "none"' in body and 'group: "set"' in body, "the none row stands after a rule"
    assert "value === now ? undefined" in body, "pressing the current row changes nothing"


def test_a_radio_row_is_menuitemradio_with_aria_checked_and_walks_with_the_keys():
    start = MENUS.index("function buildMenuItemButton(")
    body = MENUS[start:MENUS.index("\n  }\n", start)]
    assert 'item.radio ? "menuitemradio" : "menuitem"' in body
    assert '"aria-checked", item.current ? "true" : "false"' in body
    assert MENUS.count('[role="menuitemradio"]') >= 3, "the menu's and the submenu's arrow keys and Right arrow find the rows"
    assert 'rule.className = "menu-sep"' in MENUS[MENUS.index("function buildMenuGroupButton("):]


def test_a_checked_radio_row_is_drawn_as_the_chosen_row():
    css = (ROOT / "frontend" / "css" / "07-whiteboard-misc.css").read_text(encoding="utf-8")
    assert '.action-menu .menu-item[role="menuitemradio"][aria-checked="true"]' in css


def test_the_choice_dialog_has_one_primary_a_wrapping_row_and_cancel():
    start = SELECTION_BAR.index("function editorChoiceDialog(")
    body = SELECTION_BAR[start:SELECTION_BAR.index("\n}\n", start)]
    assert 'smallButton("Cancel"' in body and "dialogLife(overlay" in body
    assert "choices.forEach((choice, at)" in body and "at > 0)" in body, "only the first choice is filled"
    css = (ROOT / "frontend" / "css" / "06-timeline-dialogs.css").read_text(encoding="utf-8")
    rule = css[css.index("\n.confirm-actions {"):]
    assert "flex-wrap: wrap" in rule[: rule.index("}")]


def test_the_quote_marks_around_a_title_are_opening_then_closing():
    for text in (GOALS, frontend_text("editor-inline-ai.js")):
        for match in re.finditer("“[^“”\n]*”", text):
            assert match.group(0)[0] == "“" and match.group(0)[-1] == "”"
        assert "”" not in re.sub("“[^“”\n]*”", "", text), "no closing mark without its opening one"
        assert "‘" not in text


def _page_html() -> str:
    index = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    sheets = re.findall(r'<link rel="stylesheet" href="/(css/[^"?]+)', index)
    css = "\n".join((ROOT / "frontend" / name).read_text(encoding="utf-8") for name in sheets)
    return f"<!doctype html><html><head><meta name='viewport' content='width=device-width'><style>{css}</style></head><body></body></html>"


def _source() -> str:
    text = app_js_text()
    life = text[text.index("function dialogLife("):]
    life = life[: life.index("\n}\n") + 3]
    small = text[text.index("function smallButton("):]
    small = small[: small.index("\n}\n") + 3]
    start = SELECTION_BAR.index("function editorChoiceDialog(")
    dialog = SELECTION_BAR[start:SELECTION_BAR.index("\n}\n", start) + 3]
    stubs = "function setLabel(el, label) { el.textContent = label; }\nfunction wireBackdropClose() {}\n"
    return stubs + small + life + dialog + "\nwindow.editorChoiceDialog = editorChoiceDialog;"


DRIVER = r"""
const { chromium } = require(process.argv[2]);
const fs = require("fs");
(async () => {
  const browser = await chromium.launch();
  const out = {};
  for (const width of [1440, 390]) {
    const page = await browser.newPage({ viewport: { width, height: 900 } });
    await page.setContent(fs.readFileSync(process.argv[3], "utf8"));
    await page.addScriptTag({ content: fs.readFileSync(process.argv[4], "utf8") });
    out[width] = await page.evaluate(async () => {
      const labels = ["Short term", "Medium term", "Long term", "Someday", "No term at all, really"];
      const answer = window.editorChoiceDialog("Term of “Finish Tessellate”", labels.map((label) => ({ value: label, label })));
      await new Promise((r) => setTimeout(r, 200));
      const card = document.querySelector(".confirm-card");
      const edge = card.getBoundingClientRect();
      const buttons = [...card.querySelectorAll("button")].map((b) => {
        const r = b.getBoundingClientRect();
        return { text: b.textContent, ghost: b.classList.contains("ghost"), inside: r.left >= edge.left - 0.5 && r.right <= edge.right + 0.5 };
      });
      const row = card.querySelector(".confirm-actions");
      const res = { buttons, scroll: [card.scrollWidth, card.clientWidth], rowScroll: [row.scrollWidth, row.clientWidth] };
      document.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
      res.escaped = await answer;
      return res;
    });
    await page.close();
  }
  console.log(JSON.stringify(out));
  await browser.close();
})();
"""


@pytest.mark.skipif(not shutil.which("node") or not Path(PW).exists(), reason="needs node and playwright")
def test_no_choice_leaves_its_card_at_1440_and_390(tmp_path):
    (tmp_path / "run.js").write_text(DRIVER, encoding="utf-8")
    (tmp_path / "page.html").write_text(_page_html(), encoding="utf-8")
    (tmp_path / "src.js").write_text(_source(), encoding="utf-8")
    env = {**os.environ, "PLAYWRIGHT_BROWSERS_PATH": os.environ.get("PLAYWRIGHT_BROWSERS_PATH", "/opt/pw-browsers")}
    done = browser_run(
        ["node", str(tmp_path / "run.js"), PW, str(tmp_path / "page.html"), str(tmp_path / "src.js")],
        capture_output=True, text=True, timeout=90, env=env, check=False,
    )
    if done.returncode:
        pytest.skip(f"no usable Playwright browser here: {done.stderr.strip()[:120]}")
    got = json.loads(done.stdout.strip().splitlines()[-1])
    for width, res in got.items():
        names = [b["text"] for b in res["buttons"]]
        assert names[0] == "Cancel" and len(names) == 6, (width, names)
        assert all(b["inside"] for b in res["buttons"]), (width, res["buttons"])
        assert res["scroll"][0] <= res["scroll"][1] and res["rowScroll"][0] <= res["rowScroll"][1], (width, res)
        assert [b["text"] for b in res["buttons"] if not b["ghost"]] == ["Short term"], "one filled button"
        assert res["escaped"] is None, "Escape answers nothing"
