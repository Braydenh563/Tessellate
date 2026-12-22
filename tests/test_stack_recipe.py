"""Nothing in a panel touches the thing next to it, with no code of its own.

Source text: the owner, 2026-12-22, of a button 0px above the box under it:
"no vertical gap. this issue appears a lot". Every panel set its own
children's gaps, so a new child in a panel with no rule for it touched its
neighbour. The stack (DESIGN.md, "The stack"; 01-forms-settings.css) gives a
panel's children one step between them. `scratchpad/ui-sweeps/gaps.js` measures
the running app; this reads the source, for the panel nobody has opened yet:
a class named like a panel is either in the stack or sets a gap.
"""

from __future__ import annotations

import re

from tests._app_js import index_html_text
from tests._css_buckets import split_top
from tests._css_paths import CSS_DIR, FRONTEND_DIR

KIND = re.compile(r"^(?!ph-)[a-z][\w-]*-(?:panel|popover|pop|dialog|sheet|card|body|steps)$")

#: Panels that had neither when the rule was written, each measured at 0 pairs
#: by gaps.js: they hold one thing, or prose, or rows that pad themselves.
#: It only shrinks: a new panel takes `stack` as a second class, or a `gap`.
BEFORE_THE_STACK = set(
    """
    agent-run-body appearance-panel ask-history-panel atl-rim-body atl-sheen-body att-card bench-row-body
    bg-style-card binned-body callout-body changelog-body chat-model-panel chat-steps chord-guide-panel compress-panel
    citation-peek-body cm-run-body cm-run-panel command-palette-card dash-first-steps db-body
    doc-comment-body doc-dictionary-body doc-embed-block-body doc-prose-panel faded-card farewell-card finder-card
    first-steps from-notes-body graph-controls-body graph-pane-body graph-popup-body inbox-body lan-panel library-board-card
    lightbox-doc-body lock-card lock-forgot-card log-term-body markdown-body mm-body msg-body nm-body nmb-body
    note-embed-body notes-rail-body notif-body notif-panel notif-steps palette-body plan-steps reply-note-card reminders-card sidebar-panel skill-fact-panel
    timeline-row-body tool-preview-body tour-block-panel tour-card web-panel
    """.split()
)


def _css() -> str:
    text = "".join(p.read_text(encoding="utf-8") for p in sorted(CSS_DIR.glob("*.css")))
    return re.sub(r"/\*.*?\*/", "", text, flags=re.S)


def _stack() -> set[str]:
    """The classes the shared rule names, read from the rule itself."""
    css = _css()
    named = re.search(r":where\((\.stack,[^{]*?)\) > p:where\(:not\(:last-child\)\)", css)
    assert named, "the stack rule is gone from 01-forms-settings.css"
    flex = re.search(r"((?::where\(\.[\w-]+\),?\s*)+)\{\s*gap: var\(--space-4\);", css)
    assert flex, "the stack's gap for a panel laid out as a column is gone"
    return set(re.findall(r"(?<![\w-])\.([\w-]+)(?=,|$)", named.group(1))) | set(re.findall(r"\.([\w-]+)", flex.group(1)))


def _class_lists() -> list[set[str]]:
    source = index_html_text() + "\n".join(p.read_text(encoding="utf-8") for p in sorted((FRONTEND_DIR / "js").glob("*.js")))
    pattern = r"(?:class(?:Name)?\s*[=:]\s*|\b(?:el|make|h|node|div)\(\"[a-z0-9]+\",\s*)([\"'`])([^\"'`]+)\1"
    return [set(m.group(2).split()) for m in re.finditer(pattern, source)]


def _set_a_gap() -> set[str]:
    found: set[str] = set()
    for rule in re.finditer(r"(?:(?<=[{}])|\A)([^{}]+)\{([^{}]*)\}", _css()):
        if re.search(r"(?<![\w-])(?:row-)?gap:\s*(?!0[;\s])", rule.group(2)):
            for selector in split_top(rule.group(1)):
                subject = re.split(r"[>+~\s]+(?![^()]*\))", selector.strip())[-1]
                found |= set(re.findall(r"\.([\w-]+)", subject))
    return found


def _loose() -> set[str]:
    stack, lists = _stack(), _class_lists()
    names = {c for classes in lists for c in classes if KIND.match(c)}
    held = stack | {n for n in names for classes in lists if n in classes and classes & stack}
    return names - held - _set_a_gap()


def test_a_new_panel_is_in_the_stack_or_sets_its_gap():
    new = sorted(_loose() - BEFORE_THE_STACK)
    assert not new, f"{new}: give the element `stack` as a second class, or the class a `gap` (DESIGN.md, 'The stack')"


def test_the_list_of_older_panels_only_shrinks():
    done = sorted(BEFORE_THE_STACK - _loose())
    assert not done, f"{done} are in the stack now, or gone: take them off BEFORE_THE_STACK"


def test_the_stack_weighs_no_more_than_a_tag():
    """Any class can still set its own number, so the rule never needs an override."""
    rules = [block.rsplit("{", 1)[0] for block in re.split(r"(?<=[{])|\}", _css()) if ":where(.stack," in block]
    assert rules, "the stack rule is gone"
    for rule in rules:
        for selector in split_top(rule):
            assert re.fullmatch(r":where\(.*\) > [a-z0-9]+(?::where\(.*\))?", selector.strip(), re.S), selector


def test_the_sweep_runs_in_ci():
    stable = (FRONTEND_DIR.parent / "scratchpad" / "ui-sweeps" / "stable.txt").read_text(encoding="utf-8")
    assert re.search(r"^gaps \d+", stable, re.M), "scratchpad/ui-sweeps/gaps.js left the CI sweeps"
