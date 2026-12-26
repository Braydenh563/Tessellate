"""Source text: most of these need a whole loaded page, which only the sweeps have.

Small faults closed together: L-general-7350, 7352, L-ui-modernisation-6701."""

import re
import shutil
import subprocess

import pytest

from pathlib import Path

from tests._app_js import app_js_text

JS = app_js_text()


def test_an_observer_reads_the_last_report_of_a_batch():
    """Source text: a batch is only made by a loaded browser, and the first report of one is the stale one."""
    assert not re.findall(r"IntersectionObserver\(\s*\(\[", JS.replace("[entry], io", "entry, io"))


def test_a_reminder_about_a_note_says_its_name_not_its_markdown():
    """Source text: the three writers need a whole page to run; `noteNamePlain` has its own tests."""
    assert not re.search(r"Follow up: \$\{stripFrontmatter", JS)
    assert "const preview = noteNamePlain(entry.content, 40);" in JS


@pytest.mark.skipif(not shutil.which("node"), reason="node")
@pytest.mark.parametrize("asking", [True, False])
def test_back_answers_a_question_over_the_manual_first(asking):
    source = Path("frontend/js/router-overlays.js").read_text()
    hook = source[source.index("function routerBackHook(") :]
    hook = hook[: hook.index("\n}\n") + 3]
    script = f"""
    const routerBack = {{ swallow: 0 }}, OVERLAY_TABS = {{ Manual: 1 }};
    const tabHistory = {{ index: 1, stack: [{{ navId: "a", tab: "notes" }}, {{ navId: "b", tab: "Manual" }}] }};
    let closed = 0, went = 0;
    const document = {{ querySelector: (s) => ({str(asking).lower()} && s.includes(".confirm-overlay") ? {{}} : null) }};
    const window = {{ setTimeout: () => 0 }}, history = {{ go: (n) => (went = n) }};
    const routerCloseTopOverlay = () => ++closed > 0;
    {hook}
    console.log(routerBackHook({{ state: {{ navId: "a" }} }}), closed, went);
    """
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout.split()
    assert out == (["true", "1", "1"] if asking else ["false", "0", "0"])


def test_a_borderless_phone_card_s_dock_does_not_reach_past_it():
    """Source text: a width needs a laid out phone; 366.4px of dock headed a 364.4px card."""
    css = Path("frontend/css/07-whiteboard-misc.css").read_text(encoding="utf-8")
    assert "#chat-main > .dock:first-child,\n  #browse > .dock:first-child {\n    margin-inline: 0;" in css


def test_a_wrapped_question_keeps_clear_of_the_words_under_a_finger():
    """Source text: needs a coarse pointer and a wrapped line; the 40px question overlapped the link by 6px."""
    css = Path("frontend/css/dash-hero-lazy.css").read_text(encoding="utf-8")
    assert '[data-bit="patterns"] {\n    row-gap: var(--space-6);' in css


def test_ask_again_s_menu_rides_with_the_last_question():
    """Source text: needs a laid out row; the menu wrapped alone at 12 of 12 phone widths."""
    assert 'tail.className = "ask-again-tail";' in JS


def test_the_dashboard_says_what_has_no_category():
    """Source text: needs a loaded Dashboard with held notes; the line was checked there."""
    assert 'bits.push(["sort", `${nounCount(loose, "note")} to sort`])' in Path("frontend/js/dashboard.js").read_text(encoding="utf-8")
    assert 'openTidySheet("shelves")' in Path("frontend/js/dash-day.js").read_text(encoding="utf-8")


def test_the_history_list_has_one_name():
    """Source text: the name is markup and a label, at every width."""
    assert "Navigation history" not in Path("frontend/index.html").read_text(encoding="utf-8")
