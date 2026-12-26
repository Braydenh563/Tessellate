"""Source text: the design tokens sit in a cascade layer (L-ui-modernisation-1), from the row "Adopt CSS cascade layers (@layer tokens, base, components,
surfaces, overrides) so 08-consistency.css stops winning by specificity."
08-consistency.css has since been dissolved into the components; what is left
of the ask is the token layer. Every unlayered rule beats a layered one
whatever its specificity, so a theme, a palette or a component that sets a
token wins by being unlayered, not by out-scoring `:root[data-mode="dark"]`.

Measured before the wrap (`scratchpad`-free, a static pass over every sheet):
one token was set by a later unlayered rule of lower specificity than its
layered one, `--muted` in 02-chat-graph.css's `:root`, and that sheet sets the
dark value too, so the painted value is the same in both modes (and Classic's
pinned literals, `tests/test_theme_pins.py`, are untouched).
"""

import re
from pathlib import Path

from tests._css_buckets import split_top

ROOT = Path(__file__).resolve().parent.parent
CSS = ROOT / "frontend" / "css"
TOKENS = (CSS / "00-tokens-shell.css").read_text(encoding="utf-8")


def _strip(css: str) -> str:
    return re.sub(r"/\*.*?\*/", "", css, flags=re.S)


def _layer_bodies(css: str, name: str = "tokens") -> list[str]:
    out, i = [], 0
    while (j := css.find(f"@layer {name} {{", i)) >= 0:
        k = css.index("{", j)
        depth, m = 1, k + 1
        while depth:
            depth += {"{": 1, "}": -1}.get(css[m], 0)
            m += 1
        out.append(css[k + 1 : m - 1])
        i = m
    return out


def test_the_layer_order_is_declared_first() -> None:
    """Source text: "@layer tokens". The order statement comes before any rule,
    so a later layer name lands after it, never ahead by accident."""
    text = _strip(TOKENS)
    first_rule = re.search(r"[^\s@][^{};]*\{", text).start()
    assert text.index("@layer tokens;") < first_rule


def test_the_palette_tokens_are_layered() -> None:
    """Source text: "so 08-consistency.css stops winning by specificity". The
    base and dark palettes are inside the layer."""
    bodies = "".join(_layer_bodies(_strip(TOKENS)))
    for token in ("--card:", "--ink:", "--muted:", "--space-1:", "--target-min", "--modal-bg-opaque"):
        if token in _strip(TOKENS):
            assert token in bodies, token
    assert ':root[data-mode="dark"]' in bodies


def test_the_token_layer_holds_tokens_only() -> None:
    """Source text: "@layer tokens". A rule that styles an element is not a
    token: in a layer its `!important` would outrank every unlayered one."""
    for body in _layer_bodies(_strip(TOKENS)):
        assert "!important" not in body
        for prop in re.findall(r"(?:[{;]|^)\s*([a-z-][\w-]*)\s*:(?!:)", body, flags=re.M):
            if prop.startswith("--"):
                continue
            assert prop == "color-scheme", prop


def _rules_with_layer(css: str) -> list[tuple[str, tuple[str, ...]]]:
    """Every rule's selector and the at-rules it sits in, outermost first."""
    out: list[tuple[str, tuple[str, ...]]] = []
    stack: list[str] = []
    for m in re.finditer(r"([^{};]*)\{|\}", css):
        if m.group(0) == "}":
            stack.pop()
            continue
        head = " ".join(m.group(1).split())
        if not head.startswith("@"):
            out.append((head, tuple(s for s in stack if s.startswith("@"))))
        stack.append(head)
    return out


def test_only_the_token_sheet_opens_the_token_layer() -> None:
    """Source text: "@layer tokens, base, components, surfaces, overrides".
    The base and components layers are built too (L-ui-modernisation-3060); another
    is added by name in the order statement first, and here."""
    for sheet in sorted(CSS.glob("*.css")):
        names = set(re.findall(r"@layer ([\w-]+)", _strip(sheet.read_text(encoding="utf-8"))))
        assert names <= ({"tokens"} if sheet.name == "00-tokens-shell.css" else {"base", "components"}), sheet.name


#: A component whose own look is one rule: its class, and the sheet that holds it.
COMPONENTS = {".chip": "01-forms-settings.css", ".dock": "07-whiteboard-misc.css", ".select-opener": "07-whiteboard-misc.css"}


def test_a_component_is_written_once_in_the_components_layer() -> None:
    """L-ui-modernisation-3060: `.chip` was set in four places in three sheets and `.dock` in five in two, so what
    a kind of chip said held only if it stood later. In the layer it holds wherever it stands."""
    found: dict[str, list[tuple[str, tuple[str, ...]]]] = {c: [] for c in COMPONENTS}
    for sheet in sorted(CSS.glob("*.css")):
        for head, at in _rules_with_layer(_strip(sheet.read_text(encoding="utf-8"))):
            for one in split_top(re.sub(r":where\((\.[\w-]+)\)", r"\1", head)):
                if one in found:
                    found[one].append((sheet.name, at))
    for name, places in found.items():
        assert places and {s for s, _ in places} == {COMPONENTS[name]}, (name, places)
        assert all(at[:1] == ("@layer components",) for _, at in places), (name, places)
        #: At rest once; a second one is the phone's, beside it.
        assert len([1 for _, at in places if at == ("@layer components",)]) == 1, (name, places)


def test_an_icon_buttons_shape_is_said_in_one_place() -> None:
    """Its centring is in the layer and its box outside it, side by side; it was three rules in two sheets."""
    places = [
        (sheet.name, at)
        for sheet in sorted(CSS.glob("*.css"))
        for head, at in _rules_with_layer(_strip(sheet.read_text(encoding="utf-8")))
        if "button.icon-only" in {s.strip() for s in split_top(head)}
    ]
    assert places == [("07-whiteboard-misc.css", ("@layer components",)), ("07-whiteboard-misc.css", ())], places


def test_what_an_element_is_sits_in_the_base_layer() -> None:
    """A bare `button` or `summary` rule outside it would beat every layered component (`button.chip`'s fill)."""
    for sheet in sorted(CSS.glob("*.css")):
        for head, at in _rules_with_layer(_strip(sheet.read_text(encoding="utf-8"))):
            if {s.strip() for s in split_top(head)} & {"button", "summary"} and "@layer base" not in at:
                assert (sheet.name, head) in {("01-forms-settings.css", "button, .chip-interactive"), ("01-forms-settings.css", "button, summary")}, (
                    f"{sheet.name}: `{head}` belongs in `@layer base`"
                )


def test_a_layer_holds_no_important() -> None:
    """In a layer it would outrank every unlayered one."""
    for sheet in sorted(CSS.glob("*.css")):
        css = _strip(sheet.read_text(encoding="utf-8"))
        for name in ("base", "components"):
            for body in _layer_bodies(css, name):
                assert "!important" not in body, sheet.name
