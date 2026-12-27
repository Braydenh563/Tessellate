"""Source text: whether a hidden control has a written home is a fact of two lists and a style sheet, not of a running page.

Nothing is lost in the new design (L-ui-modernisation-8511).

The new design (`frontend/css/blend.css`) hides controls the ordinary look shows and gives each a new home. Two lists say where:
`design/blend/homes.json` (a line per feature) and `design/blend/moved.json` (a path of presses per control). These hold the
lists to the code; `scratchpad/ui-sweeps/blend-parity.js` walks the paths in a browser.
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MOVED = json.loads((ROOT / "design/blend/moved.json").read_text())
HOMES = json.loads((ROOT / "design/blend/homes.json").read_text())


def _split(text: str, mark: str) -> list[str]:
    """`text` cut at `mark` wherever no bracket is open."""
    parts, depth, start = [], 0, 0
    for at, char in enumerate(text):
        depth += (char in "([") - (char in ")]")
        if char == mark and not depth:
            parts.append(text[start:at])
            start = at + 1
    return [part.strip() for part in [*parts, text[start:]] if part.strip()]


def _hidden_ids() -> dict[str, str]:
    """Every id a rule of blend.css takes off the page by name, with the selector that does it."""
    css = re.sub(r"/\*.*?\*/", "", (ROOT / "frontend/css/blend.css").read_text(), flags=re.S)
    found: dict[str, str] = {}
    for rule in css.split("}"):
        head, _, body = rule.rpartition("{")
        if not re.search(r"(?:^|[;\s])display:\s*none", body):
            continue
        for selector in _split(head.rpartition("{")[2], ","):
            subject = _split(re.sub(r"\s*[>+~]\s*", " ", selector), " ")[-1]
            if "::" in subject:
                continue
            for name in re.findall(r"#([a-z][\w-]*)", re.sub(r":not\([^()]*(?:\([^()]*\)[^()]*)*\)", "", subject)):
                found.setdefault(name, selector)
    return found


def test_every_control_the_new_design_hides_by_name_says_where_it_went():
    homed = {key.split(">")[0] for key in MOVED}
    lost = {name: rule for name, rule in _hidden_ids().items() if name not in homed}
    assert not lost, f"hidden by blend.css with no row in design/blend/moved.json: {lost}"


def test_the_list_of_moved_controls_names_real_ones():
    page = "".join(p.read_text() for p in [ROOT / "frontend/index.html", *(ROOT / "frontend/surfaces").glob("*.html"), *(ROOT / "frontend/js").glob("*.js")])
    names = {key.split(">")[0] for key in [*MOVED, *MOVED["phone"]] if key not in ("about", "phone")}
    stale = sorted(name for name in names if not re.search(rf"""["'`#]{re.escape(name)}["'`\s]""", page))
    assert not stale, f"in design/blend/moved.json and nowhere in the app: {stale}"


def test_every_feature_has_a_home_in_the_new_design():
    source = (ROOT / "frontend/js/app-features.js").read_text()
    features = re.findall(r'\{ name: "([^"]+)"', source)
    assert len(features) > 100
    homed = {row[0] for group in HOMES for row in group[2]}
    lost = [name for name in dict.fromkeys(features) if name not in homed]
    assert not lost, f"features with no row in design/blend/homes.json: {lost}"
