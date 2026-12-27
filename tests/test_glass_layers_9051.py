"""Source text: what the compositor blurs is measured in a browser (glass-9051 sweep, 2026-12-26); what is pinned here is
which selectors may blur at all. Blur is spent once per place (docs/DESIGN.md, Glass)."""

import re
from pathlib import Path

CSS_DIR = Path("frontend/css")
CSS = {p.name: re.sub(r"/\*.*?\*/", "", p.read_text(encoding="utf-8"), flags=re.S) for p in sorted(CSS_DIR.glob("*.css"))}

#: A control sits on glass that has already blurred. Words that name one, at the end of a selector.
CONTROL = re.compile(r"(?<![\w-])(button|input|select|textarea|summary)(?![\w-])|\.(chip|seg|switch|btn|tab-btn|scroll-top|pill)[\w-]*")


def _blurred():
    for name, css in CSS.items():
        for match in re.finditer(r"(?:(?<=[{};])|\A)([^{};]+)\{([^{}]*)\}", css):
            selector, body = match.group(1).strip(), match.group(2)
            if re.search(r"(?<![-\w])backdrop-filter:(?!\s*none)", body):
                yield name, selector


def test_no_control_has_a_backdrop_filter():
    bad = []
    for name, selector in _blurred():
        for part in re.split(r",(?![^()]*\))", selector):
            #: The subject is the last compound; `:has()` and `:not()` arguments are not it.
            subject = re.split(r"[\s>+~]+", re.sub(r":(not|has|is|where)\([^()]*(\([^()]*\))*[^()]*\)", "", part).strip())[-1]
            if CONTROL.search(subject):
                bad.append(f"{name}: {part.strip()}")
    assert not bad, "a control blurs: " + "; ".join(bad)


def test_a_dim_does_not_blur_behind_a_window_that_does():
    scrims = [s for _n, s in _blurred() if re.search(r"(\.modal|\.finder|\.command-palette|#sketch|#improve)-overlay(?![\w-])[^ ]*$|::backdrop", s)]
    assert not scrims, scrims


def test_the_copies_are_tokens():
    loose = [
        f"{name}: {value}"
        for name, css in CSS.items()
        for value in re.findall(r"(?<![-\w])backdrop-filter:\s*(blur\([^;]*)", css)
    ]
    assert loose == [], loose
    shell = CSS["00-tokens-shell.css"]
    for token in ("--glass-filter:", "--glass-filter-float:"):
        assert token in shell


def test_an_open_dialog_stops_the_panes_below():
    bars = CSS["glass-bars-lazy.css"]
    block = bars[bars.index("&.modal-open") :]
    head, body = block.split("{", 1)
    assert "main" in head and "header#top-bar" in head and "#status-bar" in head
    body = body.split("}", 1)[0]
    assert all(f"{t}: none;" in body for t in ("--glass-filter", "--glass-filter-float", "--bar-blur"))
    nav = Path("frontend/js/navigation-scroll.js").read_text(encoding="utf-8")
    assert ".lock-overlay[aria-modal]" in re.search(r"const OVERLAY_SELECTOR = [^;]+;", nav).group(0)
    #: The Find box and the agent popup are that kind of dialog (`#palette-overlay`, which the Find box replaced, is gone).
    page = Path("frontend/index.html").read_text(encoding="utf-8")
    for name in ("finder-overlay", "command-palette-overlay"):
        tag = re.search(rf'<div id="{name}"[^>]*>', page).group(0)
        assert "lock-overlay" in tag and "aria-modal" in tag, tag


def test_page_cards_blur_only_over_moving_art():
    material = CSS["glass-material-lazy.css"]
    for pane in ("section.card.glass", "#browse::before", ".library-view-section > .card::before", "#tab-timeline > .card::before"):
        rule = [r for r in re.findall(r"(?:(?<=[{}])|\A)([^{}]+)\{[^{}]*backdrop-filter: none;[^{}]*\}", material) if pane in r]
        assert rule and ':not([data-bg-art="on"])' in rule[0], pane


def test_with_the_art_on_the_side_columns_and_widgets_give_their_blur_up():
    """With the art on every card blurred: 7 layers on the dashboard and Notes, and the chat's dock inside a blurred
    card. Now six or fewer and none nested (glass-9051 sweep, seven tabs)."""
    material = CSS["glass-material-lazy.css"]
    dashboard = [b for b in re.findall(r"(?:(?<=[{}])|\A)([^{}]+)\{[^{}]*backdrop-filter: none;[^{}]*\}", material) if "#tab-dashboard .card" in b]
    sides = [b for b in re.findall(r"(?:(?<=[{}])|\A)([^{}]+)\{[^{}]*backdrop-filter: none;[^{}]*\}", material) if "#chat-main" in b]
    assert dashboard and sides
    #: The side columns give theirs up only in Clear, which has none to give; the other three keep it, or the columns stand
    #: sharp beside a blurred list (five layers on Notes, still inside six).
    columns = [b for b in re.findall(r"(?:(?<=[{}])|\A)([^{}]+)\{[^{}]*backdrop-filter: none;[^{}]*\}", material) if "#notes-rail" in b]
    assert columns and "#sidebar" in columns[0] and columns[0].strip().startswith(':root[data-glass-kind="clear"]')
