"""One page column on every tab (L-ui-modernisation-479, deep audit UX-03).

At 2560 Notes, Chat, Library and Reminders sat on x 380 to 2180 while the
dashboard hero and search (children of a `display: contents` wrapper the cap
never matched), the Graph and the Timeline ran 8 to 2552. One token, one rule
on the shell, one named exception: a canvas that is the page itself.
"""

import re

from tests._css_paths import CSS_DIR, css_glob_text

#: The only full-bleed surfaces, each with the reason. A canvas is the page, so
#: capping it would be the mirror bug; its header row still sits on the column.
CANVAS_FULL_BLEED = {
    "#tab-graph > #graph-card": "the graph canvas is the page (its header column follows --page-max)",
}


def _rules(text: str):
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    for m in re.finditer(r"(?:(?<=[{}])|\A)([^{}]+)\{([^{}]*)\}", text):
        yield " ".join(m.group(1).split()), m.group(2)


def test_the_shell_carries_the_one_page_cap():
    """Source text: the cap is one CSS rule, and no test here lays out a 2560px page; the sweep measured it (L-ui-modernisation-479)."""
    shell = (CSS_DIR / "00-tokens-shell.css").read_text(encoding="utf-8")
    decls = [d for sel, d in _rules(shell) if sel == ".tab-page"]
    assert sum(len(re.findall(r"--page-max:\s*1800px", d)) for d in decls) == 1
    capped = [sel for sel, d in _rules(shell) if "max-width: var(--page-max)" in d and sel.startswith(".tab-page >")]
    assert len(capped) == 1, capped
    # Children of the dashboard's display: contents head are page children too.
    assert ".tab-page > .dash-head > *" in capped[0] and ".tab-page > *" in capped[0]


def test_the_old_token_is_gone():
    assert "--content-max" not in css_glob_text()


def test_no_tab_sets_its_own_page_cap():
    own = []
    for sel, d in _rules(css_glob_text()):
        if "--page-max:" in d and sel != ".tab-page":
            own.append(sel)
        if re.search(r"(^|;|\s)max-width:", d) and re.fullmatch(r"#tab-[a-z]+(\s*>\s*[.#]?[\w-]+)?", sel):
            own.append(sel)
    assert sorted(own) == sorted(CANVAS_FULL_BLEED), own


def test_the_full_bleed_allowlist_is_exactly_the_canvas_tabs():
    for sel in CANVAS_FULL_BLEED:
        body = next(d for s, d in _rules(css_glob_text()) if s == sel)
        assert re.search(r"max-width:\s*none", body)
    # The canvas's floating header column goes back onto the page column.
    overlay = next(d for s, d in _rules(css_glob_text()) if s == ".graph-overlay")
    assert overlay.count("var(--page-max)") == 2
