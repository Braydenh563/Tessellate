"""Source text: the rule is that no animation file holds a literal easing, which is a fact about the words in the source and not about any one run.

Brief 34's rules for the companion's motion, as built (L183, 2026-11-14).

- One curve table: every Web Animation the companion files start eases through `NMB_CURVE`
  (avatars.js), never a literal. Measured: 18 distinct easing literals across eight files became
  13 names in one table, 104 call sites, 0 literals left.
- The idle rule: a weighted pick that never takes one of the last five acts while another suits.
- The debounce: a habit waits out typing (1.5 s since the last key), at most four times, and every
  reaction keeps a 6 s gap and a budget of four a minute.
"""

from __future__ import annotations

import re
from pathlib import Path
from tests._app_js import frontend_text
from tests._js_scope import raw_whole

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"
FILES = ("avatars", "atlas-life", "atlas-micro", "atlas-motion", "companion-menu", "companion-settings", "companion-throw", "companion-travel")
AVATARS = frontend_text("avatars.js")


def _table() -> dict[str, str]:
    body = re.search(r"const NMB_CURVE = \{(.*?)\n\};", AVATARS, re.S).group(1)
    return dict(re.findall(r"^\s*(\w+): (.+?),$", body, re.M))


def test_every_companion_ease_names_the_one_table() -> None:
    used = set()
    for name in FILES:
        src = frontend_text(f"{name}.js")
        assert not re.findall(r"easing: *[\"'`]", src), f"{name}.js eases through a literal, not NMB_CURVE"
        used |= set(re.findall(r"NMB_CURVE\.(\w+)", src))
    life = raw_whole(JS / "atlas-life.js")
    lower = life[life.index("const ATLAS_LOWER_STATES = {") : life.index("const ATLAS_HAIR_STATES")]
    poses = re.findall(r'^    \w+: \{ ms: \d+, ease: "(\w+)"', lower, re.M)
    assert len(poses) >= 30 and "cubic-bezier" not in lower, "every lower-body pose names its curve (L-chat-273)"
    used |= set(poses)
    table = _table()
    assert used <= set(table), f"names missing from the table: {used - set(table)}"
    curves = {v for k, v in table.items() if k != "blend"}
    # L-chat-273 moved the bound's intent: the lower body's 18 pose springs, which L183 left outside the table, are
    # now in it as 5 names (31 distinct companion curves before, 18 now). The bound is the new total, never more.
    assert len(curves) == len(table) - 1 <= 18, "one curve per name, and no more than the 13 built plus the 5 lower springs"
    assert table["settle"] == '"cubic-bezier(0.4, 0, 0.2, 1)"', "settle is the --ease-in-out token"
    assert 120 <= int(table["blend"]) <= 400, "a joint eases into an act over 120 to 400 ms (Brief 34)"


def test_the_table_is_set_before_anything_in_the_file_runs() -> None:
    assert AVATARS.index("const NMB_CURVE = {") < AVATARS.index("const NAME_MOOD_LEXICON")


def test_the_idle_rule_and_the_debounce_hold() -> None:
    assert "const NMB_RECENT_ACTS = 5;" in AVATARS
    assert "const fresh = pool.filter(([act]) => !recent.includes(act));" in AVATARS
    assert "if (typed < 1500) {" in AVATARS and "if (wait[kind] <= 4) setTimeout(() => nameMarkBuddyReact(kind, target), 1600 - typed);" in AVATARS
    assert "const NMB_REACT_GAP = 6000;" in AVATARS and "const NMB_REACT_BUDGET = 4;" in AVATARS
