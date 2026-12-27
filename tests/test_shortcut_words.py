"""Source text: the rule is about words in the markup and scripts; what paints them runs in node here.

The keys the app says in words are the keys that are set (the owner, 2026-12-22).

One source: `DEFAULT_SHORTCUTS` and the person's own keys over it (settings-wiring.js). Help says a key with
`<kbd data-keys="palette"></kbd>`, a clause that only makes sense with the key sits in `data-keys-clause`, a script
says it with `keysOr` or `shortcutTitle`, and a setting a shortcut changes carries a `button.setting-keys` chip that
opens the key's row in Settings. The functions run here in node, over a small stand-in for the page."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from tests._app_js import app_js_text

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "frontend" / "js"
SURFACES = sorted((ROOT / "frontend" / "surfaces").glob("*.html"))
PAGES = [ROOT / "frontend" / "index.html", *SURFACES]
WIRING = (JS / "settings-wiring.js").read_text(encoding="utf-8")
SHEET = (JS / "shortcut-sheet.js").read_text(encoding="utf-8")
FIXED = (JS / "shortcut-fixed.js").read_text(encoding="utf-8")
needs_node = pytest.mark.skipif(not shutil.which("node"), reason="needs node")

#: Every action, as the setting it changes ("chip"), or why none carries its keys. A new action must be placed here.
SETTING_OF = {
    "toggleTheme": "chip", "takeOffer": "chip", "toggleCompanion": "chip", "lanPanel": "chip", "screensaver": "chip",
}  # fmt: skip
NO_SETTING = {
    "goes to a place or opens a tool": (
        "palette search find help settings whiteboard findAnything navigateBack navigateForward toast askAgent askAtlas quickSketch viewBackground"
    ),
    "makes something": "newNote quickNote pasteNote newDocument todaysNote recordMeeting newChat attachNote",
    "acts on what is in hand, and is kept nowhere": "undo redo selectionActions editorMenu save stopAI inlineAi renameRow forceReload marginNote",
    "Chat's own switch, on Chat's bar; no row in Settings": "agentMode",
}


def _table() -> dict[str, str]:
    block = WIRING[WIRING.index("const DEFAULT_SHORTCUTS") :]
    block = block[: block.index("\n};")]
    return dict(re.findall(r'^\s*(\w+):\s*\{\s*keys:\s*"([^"]+)"', block, re.M))


def _markup(text: str) -> str:
    return re.sub(r"<!--.*?-->", "", text, flags=re.S)


def test_every_action_has_a_setting_with_its_keys_or_a_reason():
    none = {name for names in NO_SETTING.values() for name in names.split()}
    assert not none & set(SETTING_OF)
    assert none | set(SETTING_OF) == set(_table()), sorted((none | set(SETTING_OF)) ^ set(_table()))
    settings = (ROOT / "frontend/surfaces/settings.html").read_text(encoding="utf-8")
    chips = re.findall(r'<button type="button" class="ghost edged setting-keys" data-keys="(\w+)" aria-label="Shortcut, change it"></button>', settings)
    assert sorted(chips) == sorted(SETTING_OF)
    assert len(chips) == settings.count("setting-keys"), "one look: the chip is written one way"


def test_every_place_that_names_an_action_names_a_real_one_and_types_no_key():
    table = _table()
    for page in PAGES:
        text = page.read_text(encoding="utf-8")
        for name in re.findall(r'data-(?:keys|keys-clause|shortcut)="(\w+)"', text):
            assert name in table, f"{page.name}: {name}"
        assert not re.findall(r'<(\w+)\b[^>]*\bdata-keys="\w+"[^>]*>(?!</\1>)', text), f"{page.name}: the key is painted, never typed"
    for name in re.findall(r'(?:keysOr|shortcutHint)\("(\w+)"', app_js_text()):
        assert name in table, name


def _node(body: str, *, mac: bool = False, saved: dict | None = None) -> dict:
    prefs = (JS / "prefs.js").read_text(encoding="utf-8")
    hints = prefs[prefs.index("const SHORTCUT_MAC =") : prefs.index("//: **The one plural helper**")]
    table = WIRING[WIRING.index("const DEFAULT_SHORTCUTS") :]
    table = table[: table.index("\n};") + 3]
    load = WIRING[WIRING.index("function loadShortcuts()") :]
    load = load[: load.index("\n}\n") + 3]
    paint = WIRING[WIRING.index("function stampShortcutTitles(") : WIRING.index("//: The chip goes to its own row")]
    script = f"""
const navigator = {{ platform: {json.dumps("MacIntel" if mac else "Win32")} }};
let saved = {json.dumps(saved or {})};
const SHORTCUT_STORE = "keyboardShortcuts";
const prefs = {{ json: () => saved, getJSON: () => saved, get: () => JSON.stringify(saved) }};
class El {{
  constructor(data, cls = "") {{ this.dataset = data; this.cls = cls; this.title = ""; this.textContent = ""; this.hidden = false; this.attrs = {{}}; }}
  closest() {{ return null; }}
  matches(sel) {{ return this.cls === sel.slice(1); }}
  getAttribute(n) {{ return this.attrs[n] ?? null; }}
  setAttribute(n, v) {{ this.attrs[n] = v; }}
  removeAttribute(n) {{ delete this.attrs[n]; }}
}}
const els = [];
const kebab = (n) => n.replace(/[A-Z]/g, (c) => "-" + c.toLowerCase());
const document = {{ querySelectorAll: (sel) => els.filter((el) => sel.split(", ").some((one) => (one[0] === "." ? el.matches(one) : Object.keys(el.dataset).some((k) => one.endsWith(`[data-${{kebab(k)}}]`))))) }};
{hints}
{table}
{load}
let shortcuts = loadShortcuts();
SHORTCUT_SOURCE.table = () => shortcuts;
const rebind = (next) => {{ saved = next; shortcuts = loadShortcuts(); stampShortcutTitles(); }};
{paint}
const out = {{}};
{body}
process.stdout.write(JSON.stringify(out));
"""
    done = subprocess.run(["node", "-e", script], capture_output=True, text=True)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


CHIP = """
const kbd = new El({ keys: "palette" }), clause = new El({ keysClause: "palette" }), chip = new El({ keys: "toggleTheme" }, "setting-keys");
els.push(kbd, clause, chip);
const look = () => [kbd.textContent, kbd.hidden, clause.hidden, chip.textContent, chip.hidden];
stampShortcutTitles(); out.start = look();
"""


@needs_node
def test_a_new_key_a_removed_key_and_a_reset_reach_every_place_at_once():
    out = _node(CHIP + """
rebind({ palette: "Ctrl+Alt+P", toggleTheme: "F9" }); out.rebound = look(); out.title = chip.title; out.label = chip.attrs["aria-label"];
rebind({ palette: "", toggleTheme: "" }); out.removed = look();
rebind({}); out.reset = look();
""")
    assert out["start"] == ["Ctrl+K", False, False, "Ctrl+Shift+L", False]
    assert out["rebound"] == ["Ctrl+Alt+P", False, False, "F9", False]
    assert out["title"] == out["label"] == "Change the shortcut for: Switch light / dark, now F9"
    assert out["removed"] == ["", True, True, "", True], "a key taken away shows nothing"
    assert out["reset"] == out["start"]


@needs_node
def test_a_mac_reads_its_own_symbols():
    out = _node(CHIP + 'out.said = [keysOr("undo", "Undo"), shortcutTitle("Undo", "undo")];', mac=True)
    assert out["start"][0] == "⌘K" and out["start"][3] == "⇧⌘L"
    assert out["said"] == ["⌘Z", "Undo (⌘Z)"]


@needs_node
def test_a_sentence_says_the_button_when_there_is_no_key():
    out = _node('out.said = [keysOr("undo", "Undo"), shortcutTitle("Undo", "undo")];', saved={"undo": ""})
    assert out["said"] == ["Undo", "Undo"]


@needs_node
def test_a_title_carries_one_key_however_it_was_written():
    """The theme button's title is written by its own script, chord and all: a reset once said the chord twice, and
    a removed key stayed. "(F2)" has no Ctrl in it to be known by."""
    out = _node("""
const own = new El({ shortcut: "toggleTheme" }), row = new El({ shortcut: "renameRow" });
els.push(own, row); row.title = "Rename";
own.title = shortcutTitle("Switch to dark mode. Right-click for Appearance", "toggleTheme");
const look = () => [own.title, row.title, own.attrs["aria-keyshortcuts"] ?? null];
stampShortcutTitles(); stampShortcutTitles(); out.start = look();
rebind({ toggleTheme: "F9", renameRow: "F4" }); out.rebound = look();
rebind({ toggleTheme: "", renameRow: "" }); out.removed = look();
rebind({}); out.reset = look();
""")
    base = "Switch to dark mode. Right-click for Appearance"
    assert out["start"] == [f"{base} (Ctrl+Shift+L)", "Rename (F2)", "Control+Shift+L"]
    assert out["rebound"] == [f"{base} (F9)", "Rename (F4)", "F9"]
    assert out["removed"] == [base, "Rename", None]
    assert out["reset"] == out["start"]


def test_the_chip_goes_to_its_row_and_a_row_can_lose_its_keys():
    click = WIRING[WIRING.index("//: The chip goes to its own row") :][:500]
    assert "openShortcutRow(chip.dataset.keys, chip)" in click
    assert '"openShortcutRow"' in (JS / "app.js").read_text(encoding="utf-8"), "the stand-in that loads the sheet"
    assert 'none.textContent = "Remove keys"' in SHEET and 'setShortcutKeys(id, "")' in SHEET


def test_the_fixed_keys_are_listed_once_and_no_key_that_can_change_is_among_them():
    for name in ("index.html", "surfaces/settings.html"):
        text = (ROOT / "frontend" / name).read_text(encoding="utf-8")
        assert '<ul class="shortcut-list" data-fixed-keys></ul>' in text, name
        assert '<li><span class="shortcut-keys">' not in text, f"{name}: a key row typed by hand"
    block = FIXED[FIXED.index("const FIXED_KEYS = [") :]
    tokens = [t for t, _ in re.findall(r'^\s*\["([^"]+)", "([^"]+)"\]', block[: block.index("\n  ];")], re.M)]
    assert len(tokens) >= 15
    bound = {keys.replace("+", " ") for keys in _table().values()}
    assert not {part for token in tokens for part in token.split(" / ")} & bound


# --- no chord of an action that can be rebound is typed by hand --------------------------------------------------

CHORDS = sorted((keys for keys in _table().values() if "+" in keys), key=len, reverse=True)
TYPED = re.compile(r"(?<![\w+])(" + "|".join(re.escape(c) for c in CHORDS) + r")(?![\w+])")

#: The surfaces that answer these chords themselves, whatever the app's own are set to, so they say them as they are:
#: a new hand-written chord anywhere else fails. Each file with the chords it may say, and the code that answers them.
OWN_KEYS = {
    "js/shortcut-sheet.js": ("Ctrl+J Ctrl+P", "the browser's own keys, named where a shortcut is about to take one (BROWSERS)"),
    "surfaces/documents.html": ("Ctrl+F", "the documents editor's keymap (documents-ide.js, CodeMirror)"),
    "surfaces/library.html": ("Ctrl+D Ctrl+F Ctrl+Shift+G Ctrl+Shift+L Ctrl+Shift+P", "the board's menus, held to WB_COMMANDS by test_wb_commands.py"),
    "surfaces/settings.html": ("Ctrl+Shift+B", "the browser's own bookmarks bar"),
    "js/capture-card.js": ("Ctrl+S", "the capture card's own keydown"),
    "js/diagram-bar.js": ("Ctrl+Z", "the diagram builder's own history"),
    "js/diagram-kindbar.js": ("Ctrl+Z", "the diagram builder's own history"),
    "js/diagram-kinds.js": ("Ctrl+Z", "the diagram builder's own history"),
    "js/documents-callouts.js": ("Ctrl+Z Ctrl+Shift+Z", "CodeMirror's history"),
    "js/documents-code-debug.js": ("Ctrl+J Ctrl+Shift+Y Ctrl+Shift+D", "the code panel's keys (documents-code-run.js)"),
    "js/documents-code-format.js": ("Ctrl+Z", "CodeMirror's history"),
    "js/documents-code-run.js": ("Ctrl+J", "the handler itself"),
    "js/documents-codekit.js": ("Ctrl+Z", "CodeMirror's history"),
    "js/documents-commands.js": (
        "Ctrl+S Ctrl+F Ctrl+/ Ctrl+K Ctrl+Shift+K Ctrl+D Ctrl+J Ctrl+Shift+Y Ctrl+Shift+D Ctrl+Shift+P Alt+Enter",
        "the editor's command table",
    ),
    "js/documents-comments.js": ("Ctrl+Z", "CodeMirror's history"),
    "js/find-box.js": ("Alt+Enter", "the Find box's own key, like its Ctrl+Enter: neither is in Settings"),
    "js/editor-inline-ai.js": ("Alt+Enter", "the documents editor's own quick-fix key"),
    "js/documents-ide.js": ("Ctrl+Shift+P Ctrl+Shift+K Ctrl+K Ctrl+S", "the handler itself"),
    "js/documents-prose-check.js": ("Ctrl+Z", "CodeMirror's history"),
    "js/documents-prose-suggest.js": ("Ctrl+Z", "CodeMirror's history"),
    "js/documents-templates.js": ("Ctrl+Shift+P", "the code editor's command list"),
    "js/settings-wiring.js": (" ".join(CHORDS), "DEFAULT_SHORTCUTS itself"),
    "js/sketch-pad.js": ("Ctrl+Z Ctrl+Shift+Z", "the sketch pad's own history"),
    "js/translate.js": ("Ctrl+Z", "the text field's own undo"),
    "js/whiteboard-commands.js": ("Ctrl+D Ctrl+F Ctrl+Shift+G Ctrl+Shift+L Ctrl+Shift+P", "WB_COMMANDS, the board's own keys"),
    "js/whiteboard-keys.js": ("Ctrl+Shift+L", "a board gesture"),
    "js/whiteboard-pointer.js": ("Ctrl+Shift+L", "a board gesture"),
}


def _typed() -> dict[str, set[str]]:
    from tessellate.api.asset_strip import strip_js_comments

    found: dict[str, set[str]] = {}
    for path in [*PAGES, *sorted(JS.glob("*.js"))]:
        #: Bytes: conftest.py hands a reader of index.html the page with every surface put back in it.
        text = path.read_bytes().decode("utf-8")
        text = strip_js_comments(text) if path.suffix == ".js" else re.sub(r"</kbd>\s*\+?\s*<kbd>", "+", _markup(text))
        hits = set(TYPED.findall(text))
        if hits:
            found[path.relative_to(ROOT / "frontend").as_posix()] = hits
    return found


def test_no_chord_that_can_be_rebound_is_typed_by_hand():
    typed = _typed()
    new = {name: sorted(hits - set(OWN_KEYS.get(name, ("",))[0].split())) for name, hits in typed.items()}
    new = {name: hits for name, hits in new.items() if hits}
    assert not new, (
        'a key that can be changed in Settings is written by hand. In markup use <kbd data-keys="action"></kbd>, in a '
        f"script keysOr(action, word) or shortcutTitle(words, action); or name the surface that owns it here: {new}"
    )


def test_the_named_exceptions_are_all_still_true():
    typed = _typed()
    stale = {name: sorted(set(said.split()) - typed.get(name, set())) for name, (said, _) in OWN_KEYS.items()}
    assert not {name: gone for name, gone in stale.items() if gone}, "an exception nothing needs: take it out"


def test_the_painter_leaves_other_data_keys_alone():
    """A help topic's summary holds its keywords in `data-keys`, and the writing checker marks its panel with it:
    painting every `[data-keys]` emptied the Help list at the first rebind."""
    paint = (JS / "settings-wiring.js").read_text(encoding="utf-8").split("function paintKeys(")[1].split("\n}\n")[0]
    assert 'querySelectorAll("[data-keys]")' not in paint
    assert 'querySelectorAll("kbd[data-keys], .setting-keys")' in paint


def test_every_key_slot_is_one_the_page_fills():
    """Source text: a `<span data-keys>` renders empty with no error (the Dashboard's search box lost its shortcut so, 2026-12-22)."""
    pages = [ROOT / "frontend" / "index.html", *sorted((ROOT / "frontend" / "surfaces").glob("*.html"))]
    unfilled = [
        f"{page.name}: {tag[:120]}"
        for page in pages
        for tag, action in re.findall(r'(<\w+[^>]*\sdata-keys="([^"]*)"[^>]*>)', page.read_text(encoding="utf-8"))
        if action in _table() and not tag.startswith("<kbd") and "setting-keys" not in tag
    ]
    assert not unfilled, "paintKeys fills only `kbd[data-keys]` and `.setting-keys`:\n" + "\n".join(unfilled)
