"""Source text: a line that never wins leaves no trace in the page, so only the sheet can show it.

A line a later one always overrides is not written (docs/DESIGN.md, Shape of the CSS).

The boot sheets had 47: the same selector, in the same media query, set the same property twice, so the first value
was never drawn and a reader who edited it saw nothing change. Compared by exact selector and context, so a fallback
inside one rule, a different specificity or another query is left alone."""

from __future__ import annotations

import re
from collections import Counter

from tests._css_paths import CSS_FILES


def _split(text: str, at: str) -> list[str]:
    parts, depth, quote, start = [], 0, "", 0
    for i, ch in enumerate(text):
        if quote:
            quote = "" if ch == quote else quote
        elif ch in "\"'":
            quote = ch
        elif ch in "([":
            depth += 1
        elif ch in ")]":
            depth -= 1
        elif ch == at and not depth:
            parts.append(text[start:i])
            start = i + 1
    return [p for p in (*parts, text[start:]) if p.strip()]


def _rules(css: str) -> list[tuple[tuple[str, ...], str, str]]:
    """(the at-rules around it, selector, declarations) of every style rule, in source order."""
    out, stack, start = [], [], 0
    for m in re.finditer(r"\"(?:\\.|[^\"\\])*\"|'(?:\\.|[^'\\])*'|[{};]", css):
        if m[0] == "{":
            stack.append((" ".join(css[start : m.start()].split()), m.end()))
        elif m[0] == "}" and stack:
            head, body = stack.pop()
            if not head.startswith("@"):
                own = css[body : m.start()]
                #: A nested rule's lines are its own, not its parent's.
                while (flat := re.sub(r"[^{};]*\{[^{}]*\}", ";", own)) != own:
                    own = flat
                out.append((tuple(h for h, _ in stack), head, own))
        elif m[0] != ";" or (stack and not stack[-1][0].startswith("@")):
            continue
        start = m.end()
    return out


def test_no_declaration_is_overridden_by_the_same_selector_later() -> None:
    rules = []
    for path in dict.fromkeys(CSS_FILES):
        css = re.sub(r"/\*.*?\*/", "", path.read_text(encoding="utf-8"), flags=re.S)
        rules += [(path.name, *rule) for rule in _rules(css)]
    later: set[tuple] = set()
    dead = []
    for name, context, selector, body in reversed(rules):
        #: The boot sheets load in one order; the late ones arrive in any, so each is only compared with itself.
        context = ("boot" if name[0].isdigit() else name, *context)
        if any(not c.startswith("@") or c.startswith(("@keyframes", "@layer")) for c in context[1:]):
            continue
        selectors = [" ".join(s.split()) for s in _split(selector, ",")]
        pairs = [d.split(":", 1) for d in _split(body, ";") if ":" in d and "!important" not in d]
        props = Counter(p.strip() for p, _ in pairs)
        for prop, times in props.items():
            if times == 1 and all((context, s, prop) in later for s in selectors):
                dead.append(f"{name}: {selector[:70]} {{ {prop} }}")
        later.update((context, s, p) for s in selectors for p in props)
    assert len(rules) > 5000, "the parser lost the sheets"
    assert not dead, "set again later by the same selector: delete the first\n  " + "\n  ".join(dead)


def test_the_library_sheet_needs_no_exclusion_chain():
    """A rule moved here from a boot sheet once carried a list of the rules it had to lose to, 145 names at the
    longest, in `:where(:not(...))`. Every name was checked against the app's own elements (samecss.js); a rule that
    has to lose to another stands above it."""
    css = next(p for p in CSS_FILES if p.name == "library-lazy.css").read_text(encoding="utf-8")
    assert css.count(":where(:not(") == 0


def test_a_new_kind_of_icon_button_is_added_to_no_list():
    """What a plain icon button looks like was `button.icon-only` less six named kinds, spelled in four sheets, and a
    new kind had to be added to each. It is one rule as light as `button` (01-forms-settings.css): a kind's own rule
    wins. The kinds that keep their fill are the two that rule names."""
    kinds = re.compile(r":not\([^)]*\.(status-item|wb-tool|tool-btn|graph-popup-tool-primary)\b")
    listed = [
        f"{p.name}: {sel.strip()[:120]}"
        for p in CSS_FILES
        for sel in re.findall(r"[^{};]*\{", re.sub(r"/\*.*?\*/", "", p.read_text(encoding="utf-8"), flags=re.S))
        if re.search(r"\.icon-(only|button)", sel) and kinds.search(sel)
    ]
    assert listed == []


def test_no_button_rule_is_a_button_less_four_other_things():
    """98 rules said what a button is by what it is not, one `:not()` a kind. Six named kinds are gone from the icon
    buttons (above) and the Settings lists are said once. The two in glass-controls-lazy.css stay: they name states,
    chained because the glass lint splits a selector on commas."""
    long = []
    for p in CSS_FILES:
        if p.name == "glass-controls-lazy.css":
            continue
        css = re.sub(r"/\*.*?\*/", "", p.read_text(encoding="utf-8"), flags=re.S)
        for sel in re.findall(r"[^{};]+(?=\{)", css):
            for one in re.findall(r"(?:^|[\s>+~(,])(button\b[^\s>+~]*(?:\([^()]*\)[^\s>+~]*)*)", sel):
                if one.count(":not(") >= 4:
                    long.append(f"{p.name}: {one[:120]}")
    assert long == []
