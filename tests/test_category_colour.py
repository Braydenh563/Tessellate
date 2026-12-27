"""A category's own colour, chosen by the person (INBOX 441 (4)).

The owner: "there is no way to customise the colour of categories." Until now
every category's colour was a hash of its name (a dot) or its place in the
sorted list (the graph). A category now stores an optional `colour`: one of
the palette keys the swatch picker offers, or a `#rrggbb` hex, or nothing
(automatic). The stored value rides on the categories list, so every surface
that draws a category reads it from the one place.
"""

from __future__ import annotations

import itertools
import json
import math
import re
import shutil
import sqlite3
import subprocess
import tempfile
from pathlib import Path

import pytest

from tessellate.entry.schemas import NOTE_COLOURS
from tessellate.core.database_manager import DatabaseManager
from tests._app_js import frontend_text


def _note(client, text, category):
    entry = client.post("/entries", json={"content": text}).json()
    client.put(f"/entries/{entry['id']}", json={"category": category})
    return entry["id"]


def _cats(client):
    return {c["name"]: c for c in client.get("/categories").json()}


def test_a_category_has_no_colour_until_one_is_chosen(client):
    _note(client, "a", "Work")
    assert _cats(client)["Work"]["colour"] is None


def test_set_a_palette_key_and_read_it_back(client):
    _note(client, "a", "Work")
    cid = _cats(client)["Work"]["id"]
    done = client.put(f"/categories/{cid}/colour", json={"colour": "teal"})
    assert done.status_code == 200
    assert done.json() == {"id": cid, "name": "Work", "colour": "teal"}
    assert _cats(client)["Work"]["colour"] == "teal"


def test_a_hex_is_accepted_and_lowercased(client):
    _note(client, "a", "Work")
    cid = _cats(client)["Work"]["id"]
    done = client.put(f"/categories/{cid}/colour", json={"colour": "#AB12cD"})
    assert done.status_code == 200
    assert _cats(client)["Work"]["colour"] == "#ab12cd"


def test_null_clears_it_back_to_automatic(client):
    _note(client, "a", "Work")
    cid = _cats(client)["Work"]["id"]
    client.put(f"/categories/{cid}/colour", json={"colour": "red"})
    cleared = client.put(f"/categories/{cid}/colour", json={"colour": None})
    assert cleared.status_code == 200 and cleared.json()["colour"] is None
    assert _cats(client)["Work"]["colour"] is None


@pytest.mark.parametrize(
    "bad",
    ["chartreuse", "#abc", "#12345g", "ff0000", "red; background: url(x)", "", " teal", "#1234567", 7, ["red"]],
)
def test_anything_else_is_refused_and_nothing_is_stored(client, bad):
    _note(client, "a", "Work")
    cid = _cats(client)["Work"]["id"]
    refused = client.put(f"/categories/{cid}/colour", json={"colour": bad})
    assert refused.status_code == 422
    assert _cats(client)["Work"]["colour"] is None


def test_a_missing_field_is_refused(client):
    _note(client, "a", "Work")
    cid = _cats(client)["Work"]["id"]
    assert client.put(f"/categories/{cid}/colour", json={}).status_code == 422


def test_an_unknown_category_is_a_400_like_its_siblings(client):
    assert client.put("/categories/99999/colour", json={"colour": "red"}).status_code == 400


def test_rename_keeps_the_colour_and_a_merge_keeps_the_targets(client):
    _note(client, "a", "Wrok")
    _note(client, "b", "Work")
    cats = _cats(client)
    client.put(f"/categories/{cats['Wrok']['id']}/colour", json={"colour": "pink"})
    client.put(f"/categories/{cats['Work']['id']}/colour", json={"colour": "green"})
    # A plain rename carries the colour with the row.
    client.put(f"/categories/{cats['Wrok']['id']}", json={"name": "Scratch"})
    assert _cats(client)["Scratch"]["colour"] == "pink"
    # Renaming onto an existing name merges; the survivor keeps its own.
    client.put(f"/categories/{_cats(client)['Scratch']['id']}", json={"name": "Work"})
    cats = _cats(client)
    assert "Scratch" not in cats and cats["Work"]["colour"] == "green"


def test_the_agent_created_category_starts_automatic(client):
    client.post("/categories", json={"name": "Garden"})
    assert _cats(client)["Garden"]["colour"] is None


def test_a_database_that_needs_the_per_space_rebuild_keeps_its_colours(tmp_path):
    """The rebuild copies the rows into a new table. A column it left out would
    be gone after it, and a `colour` the person chose would silently disappear
    on the one start that rebuilds (`database_ids`)."""
    path = tmp_path / "old.db"
    conn = sqlite3.connect(str(path))
    try:
        conn.execute(
            "CREATE TABLE categories (id INTEGER NOT NULL PRIMARY KEY,"
            " name VARCHAR(100) NOT NULL UNIQUE, description TEXT, created_at DATETIME,"
            " colour VARCHAR(16))"
        )
        conn.execute("INSERT INTO categories (id, name, colour) VALUES (1, 'Work', 'teal')")
        conn.execute("INSERT INTO categories (id, name, colour) VALUES (2, 'Home', NULL)")
        conn.commit()
    finally:
        conn.close()
    DatabaseManager(path)
    conn = sqlite3.connect(str(path))
    try:
        rows = dict(conn.execute("SELECT name, colour FROM categories"))
    finally:
        conn.close()
    assert rows == {"Work": "teal", "Home": None}


def test_the_column_arrives_on_a_database_that_never_had_it(tmp_path):
    path = tmp_path / "older.db"
    conn = sqlite3.connect(str(path))
    try:
        conn.execute(
            "CREATE TABLE categories (id INTEGER NOT NULL PRIMARY KEY,"
            " name VARCHAR(100) NOT NULL UNIQUE, description TEXT, created_at DATETIME)"
        )
        conn.execute("INSERT INTO categories (id, name) VALUES (1, 'Work')")
        conn.commit()
    finally:
        conn.close()
    DatabaseManager(path)
    conn = sqlite3.connect(str(path))
    try:
        assert dict(conn.execute("SELECT name, colour FROM categories")) == {"Work": None}
    finally:
        conn.close()


def test_the_migration_alone_adds_the_column(tmp_path):
    """The Alembic step, not the startup auto-migrator, is what is checked: a
    database stood at the revision before this one, with `categories` lacking
    the column, gains it from `upgrade` and keeps its rows."""
    from tessellate.core.database_manager import _ensure_alembic_baseline

    path = tmp_path / "migrate.db"
    DatabaseManager(path)
    conn = sqlite3.connect(str(path))
    try:
        conn.execute("ALTER TABLE categories DROP COLUMN colour")
        conn.execute("INSERT INTO categories (id, name, workspace_id, created_at) VALUES (7, 'Work', 'default', '2026-01-01 00:00:00')")
        conn.execute("CREATE TABLE alembic_version (version_num VARCHAR(32) NOT NULL)")
        conn.execute("INSERT INTO alembic_version VALUES ('d3b7c2a91e45')")
        conn.commit()
    finally:
        conn.close()
    _ensure_alembic_baseline(path)
    conn = sqlite3.connect(str(path))
    try:
        assert conn.execute("SELECT name, colour FROM categories").fetchall() == [("Work", None)]
        assert conn.execute("SELECT version_num FROM alembic_version").fetchall() == [(_alembic_head(),)]
    finally:
        conn.close()


# ---- the frontend: one function, twelve swatches that read in both themes ----

ROOT = Path(__file__).resolve().parents[1]
FRONTEND = ROOT / "frontend"

#: The lightest and darkest grounds a dot is drawn on, from the tokens in
#: 00-tokens-shell.css: the light page's gradient stops and white, the dark
#: page's stops and the dark modal ground.
LIGHT_GROUNDS = ("#ffffff", "#e9edfb", "#f6f2ec", "#e6f1f2")
DARK_GROUNDS = ("#0e1017", "#171a26", "#0f1720", "#181b25", "#2a2f40")


def _palette() -> dict[str, str]:
    source = frontend_text("notes-list.js")
    block = re.search(r"const CATEGORY_PALETTE = \{(.*?)\};", source, re.S)
    assert block, "notes-list.js has no CATEGORY_PALETTE"
    return dict(re.findall(r'([a-z]+):\s*"(#[0-9a-f]{6})"', block.group(1)))


def _luminance(hex_colour: str) -> float:
    def channel(i: int) -> float:
        c = int(hex_colour[i : i + 2], 16) / 255
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4

    return 0.2126 * channel(1) + 0.7152 * channel(3) + 0.0722 * channel(5)


def _contrast(a: str, b: str) -> float:
    hi, lo = sorted((_luminance(a), _luminance(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def test_the_palette_keys_are_the_ones_the_picker_draws():
    """The server's list and the swatches in notes-list.js are one list. A key the
    picker offers that the server refuses would be a swatch that does
    nothing, so the two are compared here rather than trusted."""
    palette = _palette()
    assert tuple(palette) == NOTE_COLOURS
    assert 10 <= len(palette) <= 12


def test_every_swatch_reads_as_a_dot_in_both_themes():
    """WCAG 1.4.11: a graphical mark needs 3:1 against what it sits on. One
    hex per swatch serves light and dark, so each must clear every ground."""
    for key, hex_colour in _palette().items():
        for ground in LIGHT_GROUNDS + DARK_GROUNDS:
            ratio = _contrast(hex_colour, ground)
            assert ratio >= 3.0, f"{key} {hex_colour} on {ground} is {ratio:.2f}:1"


def test_swatches_are_distinct_hues():
    colours = list(_palette().values())
    assert len(set(colours)) == len(colours)


def test_every_surface_asks_the_one_function():
    """A dot, chip, node or legend swatch that computes its own colour would
    ignore the person's choice. Dots go through `paintCategoryDot`, the graph
    through `categoryDotColour`, the dashboard through `categoryColour`."""
    for name in ("categories-panel.js", "library.js", "note-cards.js", "timeline.js"):
        text = (FRONTEND / "js" / name).read_text(encoding="utf-8")
        assert "categoryDotColour(" not in text, name
        #: The picker's own preview shows a colour not yet chosen, so it
        #: sets the property itself; every other dot is `paintCategoryDot`.
        if name != "categories-panel.js":
            assert '"--category-dot"' not in text, f"{name} sets the dot itself"
    for name in ("graph.js", "graph-layout.js", "graph-trace.js", "graph-render.js", "graph-search.js", "graph-popup.js", "graph-popup-more.js", "graph-minimap.js", "graph-canvas.js"):
        text = (FRONTEND / "js" / name).read_text(encoding="utf-8")
        assert not re.search(r"scaleOrdinal\(\s*data\.categories", text), name
    dash = frontend_text("dashboard.js")
    assert "hsl(${hueFor(cat.name)}" not in dash.replace("categoryColour(cat.name, `hsl(${hueFor(cat.name)}", "")
    assert "hueFor(group.name)" not in dash
    #: L-ui-modernisation-487: the three automatic palettes are one, `categoryAutoDot`.
    art = frontend_text("dash-art.js")
    assert "categoryDotColour(name)" in art and "categoryMark(" in art
    assert "categoryDotColour" in frontend_text("graph-canvas-render.js")


def _alembic_head() -> str:
    """The migrations' head, read rather than written here: a pinned id goes
    stale the moment the next migration lands (two did, the same day)."""
    from alembic.config import Config
    from alembic.script import ScriptDirectory

    root = Path(__file__).resolve().parents[1]
    config = Config(str(root / "alembic.ini"))
    config.set_main_option("script_location", str(root / "migrations"))
    return ScriptDirectory.from_config(config).get_current_head()


def _ring(counts) -> dict[int, list[str]]:
    """`categoryRing` run in node for each count: the region from its `const` to the dot picker after it."""
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    text = frontend_text("notes-list.js")
    region = text[text.index("const categoryRing") : text.index("const categoryAutoDot")]
    #: A file, not `node -e`: the conftest's installer guard refuses any argv with "pip" in it.
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as handle:
        handle.write(region + f"\nconsole.log(JSON.stringify(Object.fromEntries({list(counts)}.map((n) => [n, categoryRing(n)]))));\n")
    try:
        out = subprocess.run([node, handle.name], capture_output=True, text=True, timeout=60, check=True)
    finally:
        Path(handle.name).unlink(missing_ok=True)
    return {int(n): ring for n, ring in json.loads(out.stdout).items()}


def _oklab(hex_colour: str) -> tuple[float, float, float]:
    def channel(i: int) -> float:
        c = int(hex_colour[i : i + 2], 16) / 255
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    r, g, b = channel(1), channel(3), channel(5)
    lms = (
        (0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b) ** (1 / 3),
        (0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b) ** (1 / 3),
        (0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b) ** (1 / 3),
    )
    long_, medium, short = lms
    return (
        0.2104542553 * long_ + 0.7936177850 * medium - 0.0040720468 * short,
        1.9779984951 * long_ - 2.4285922050 * medium + 0.4505937099 * short,
        0.0259040371 * long_ + 0.7827717662 * medium - 0.8086757660 * short,
    )


def _hue(hex_colour: str) -> float:
    _, a, b = _oklab(hex_colour)
    return math.degrees(math.atan2(b, a)) % 360


def test_automatic_colours_are_spread_apart_and_read_in_both_themes():
    """L-graph-1806: the owner's 41-note map drew three near-identical blues, a muddy gold and two
    olives from a fixed list of twelve (closest pair 18.6 degrees of OKLCH hue apart, OKLab distance
    0.056). The ring is now made for the count: every colour clears 3:1 on every ground, none is in
    the olive and mustard band, all share one lightness, and up to eleven categories no two are
    within 25 degrees of hue or 0.07 of OKLab distance (the old list's best eleven reached 0.0697)."""
    rings = _ring(range(1, 17))
    for n, ring in rings.items():
        assert len(ring) == n and len(set(ring)) == n, n
        for hex_colour in ring:
            for ground in LIGHT_GROUNDS + DARK_GROUNDS:
                assert _contrast(hex_colour, ground) >= 3.0, f"{n}: {hex_colour} on {ground}"
            assert not 64 < _hue(hex_colour) < 133, f"{n}: {hex_colour} is olive or mustard"
            assert abs(_oklab(hex_colour)[0] - 0.6) < 0.005, f"{n}: {hex_colour} is off the ring's lightness"
        if 2 <= n <= 11:
            hues = sorted(map(_hue, ring))
            gaps = [(hues[(i + 1) % n] - hues[i]) % 360 for i in range(n)]
            closest = min(math.dist(_oklab(a), _oklab(b)) for a, b in itertools.combinations(ring, 2))
            assert min(gaps) >= 25, f"{n}: hues {min(gaps):.1f} degrees apart"
            assert closest >= 0.07, f"{n}: two colours {closest:.4f} apart"


def test_uncategorised_is_grey_and_the_ring_counts_the_others():
    text = frontend_text("notes-list.js")
    grey = re.search(r'const CATEGORY_NONE_DOT = "(#[0-9a-f]{6})"', text).group(1)
    for ground in LIGHT_GROUNDS + DARK_GROUNDS:
        assert _contrast(grey, ground) >= 3.0, ground
    assert 'name === "Uncategorised") return CATEGORY_NONE_DOT' in text


def test_a_category_keeps_its_colour_when_others_come_go_or_change_name(client, session):
    """A tester added a category and two others changed colour: the ring was re-cut for the new count. Each category
    now keeps the place it was given: another made, deleted or renamed leaves it, and a new one takes the free place."""
    def places():
        return {c["name"]: c["place"] for c in client.get("/categories").json() if c["name"] != "Uncategorised"}

    for name in ("Health", "Home", "Work"):
        client.post("/categories", json={"name": name})
    first = places()
    assert sorted(first.values()) == [0, 1, 2]
    client.post("/categories", json={"name": "Aardvark"})
    ids = {c["name"]: c["id"] for c in client.get("/categories").json()}
    client.delete(f"/categories/{ids['Home']}")
    client.put(f"/categories/{ids['Health']}", json={"name": "Wellbeing"})
    now = places()
    assert now["Wellbeing"] == first["Health"] and now["Work"] == first["Work"] and now["Aardvark"] == 3
    client.post("/categories", json={"name": "Garden"})
    assert places()["Garden"] == first["Home"]


def test_the_first_eight_places_are_told_apart():
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    text = frontend_text("notes-list.js")
    region = text[text.index("const categoryRing") : text.index("function categoryColour")]
    script = region + """
const categoryMeta = new Map(Array.from({ length: 8 }, (_, i) => ["n" + i, { place: i }]));
console.log(JSON.stringify([...categoryMeta.keys()].map(categoryAutoDot)));
"""
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as handle:
        handle.write(script)
    try:
        eight = json.loads(subprocess.run([node, handle.name], capture_output=True, text=True, timeout=60, check=True).stdout)
    finally:
        Path(handle.name).unlink(missing_ok=True)
    assert min(math.dist(_oklab(a), _oklab(b)) for a, b in itertools.combinations(eight, 2)) >= 0.08
