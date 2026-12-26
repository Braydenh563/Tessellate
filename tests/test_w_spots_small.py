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
