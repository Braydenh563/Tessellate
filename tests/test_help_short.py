"""Source text: the limits are on the words themselves, wherever a page or a script writes them.

Help people will read (the owner, 2026-12-22, with a picture of a 250-word '?' that scrolled: "a lot of the
tooltips are just walls of text I cant be bothered to read and they are hard to look at or understand").

The cause was a habit: every feature added its sentence to the nearest popover, and nothing took one out. So the
limits are held here, and standing order 13 sends a new feature to its Guide topic. The recipe is docs/DESIGN.md,
"Words": one sentence saying what the thing is for, at most four short rows, one link into the Guide."""

from __future__ import annotations

import html
import json
import re
import shutil
import subprocess
from functools import lru_cache
from pathlib import Path

import pytest

from tessellate.ai import help_page
from tessellate.ai.help_chat import HELP_TOPICS
from tessellate.core import names

ROOT = Path(__file__).resolve().parents[1]
FRONTEND = ROOT / "frontend"
JS = FRONTEND / "js"

CARD_WORDS = 60
CARD_ROWS = 4
LEAD_WORDS = 3
ROW_WORDS = 14
SENTENCE_WORDS = 20
HINT_WORDS = 25
TITLE_WORDS = 12
PAGE_LINE_WORDS = 30
PAGE_LINES = 8
#: A topic this long in one block is a wall again.
PAGE_HEADED_FROM = 450

#: The Guide is behind the lock, so a card on the lock screen holds its steps and offers no link.
SIGNED_OUT = {"lock-lan-cert-help", "lock-forgot-help"}

_TOPICS = {t["id"]: t for t in HELP_TOPICS}


def _surfaces() -> list[Path]:
    return [FRONTEND / "index.html", *sorted((FRONTEND / "surfaces").glob("*.html"))]


def _words(text: str) -> int:
    return len(text.split())


def _plain(markup: str) -> str:
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"<!--.*?-->", "", markup, flags=re.S))).split())


def _sentences(text: str) -> int:
    """How many sentences; a "?" that names the key ("Press ? for keys") ends none."""
    return len(re.findall(r"(?<! )[.?!](?=\s|$)", text)) or 1


def _element(markup: str, start: re.Match) -> str:
    """The element's inner markup, by counting its own tag (a template's content is text to `html.parser`)."""
    depth = 1
    for tag in re.finditer(rf"<(/?){start[1]}\b[^>]*>", markup[start.end():]):
        depth += -1 if tag[1] else 1
        if not depth:
            return markup[start.end(): start.end() + tag.start()]
    raise AssertionError(f"unclosed {start[0][:80]}")


@lru_cache(maxsize=1)
def _rows_only(items: str) -> bool:
    """A list whose every row opens on its bold name."""
    rows = [row.strip() for row in items.split("</li>")]
    return len(rows) > 1 and not rows[-1] and all(re.match(r"<li>\s*<b>", row) for row in rows[:-1])


def _static_cards() -> dict[str, dict]:
    """Every `data-help-for` panel written as markup: its sentence, its rows and what is around them."""
    out: dict[str, dict] = {}
    pages = {path: path.read_text(encoding="utf-8") for path in _surfaces()}
    wanted = {i for text in pages.values() for i in re.findall(r'data-help-for="([^"]+)"', text)}
    for text in pages.values():
        for start in re.finditer(r'<(\w+)\b[^>]*\bid="([^"]+)"[^>]*>', text):
            if start[2] not in wanted or start[2] in out:
                continue
            inner = re.sub(r"<!--.*?-->|</?template>", "", _element(text, start), flags=re.S)
            #: One list, or one per kind of file with the others hidden by CSS (`doc-dock-help`): the reader sees one.
            lists = [
                [
                    (_plain(m[1]), _plain(m[2]), re.findall(r'<kbd\b[^>]*data-keys="([^"]+)"', m[2]))
                    for m in re.finditer(r"<li>\s*<b>(.*?)</b>(.*?)</li>", rows, re.S)
                ]
                for rows in re.findall(r"<ul\b[^>]*>(.*?)</ul>", inner, re.S)
            ]
            rest = re.sub(r"<ul\b[^>]*>(.*?)</ul>", lambda m: "" if _rows_only(m[1]) else m[0], inner, flags=re.S)
            #: The browser's own steps for allowing notifications, filled in by reminder-notify.js.
            rest = re.sub(r"<p\b[^>]*>.*?</p>", "", rest, count=1, flags=re.S).replace('<div class="notif-steps"></div>', "")
            first = re.search(r"<p\b[^>]*>(.*?)</p>", inner, re.S)
            out[start[2]] = {
                "sentence": _plain(first[1]) if first else "", "lists": lists or [[]], "rest": rest.strip(),
                "guide": (re.search(r'data-guide="([^"]*)"', start[0]) or [None, ""])[1], "kbd": re.findall(r"<kbd\b[^>]*>", inner),
            }
    return out


_JS_PROBE = r"""
const fs = require("fs");
const out = [];
for (const file of process.argv.slice(2)) {
  const src = fs.readFileSync(file, "utf8");
  for (const at of src.matchAll(/(?<![\w.] ?|function )helpCard\(/g)) {
    let depth = 0, end = at.index + 8, quote = "";
    for (; end < src.length; end += 1) {
      const ch = src[end];
      if (quote) { if (ch === "\\") end += 1; else if (ch === quote) quote = ""; continue; }
      if ("\"'`".includes(ch)) quote = ch;
      else if (ch === "(") depth += 1;
      else if (ch === ")" && !(depth -= 1)) break;
    }
    const args = src.slice(at.index + 9, end);
    const scope = new Proxy({}, { has: (_, k) => typeof k === "string", get: (_, k) => (k === Symbol.unscopables ? undefined : () => "Atlas") });
    let card;
    try { card = new Function("scope", `with (scope) { return [${args}]; }`)(scope); }
    catch (err) { card = [`${file}: ${err.message}`]; }
    out.push({ file: file.split("/").pop(), id: typeof card[0] === "string" ? card[0] : "built", sentence: card[2], rows: card[3] || [], guide: card[4] || "" });
  }
}
process.stdout.write(JSON.stringify(out));
"""


@lru_cache(maxsize=1)
def _js_cards() -> list[dict]:
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    files = [str(p) for p in sorted(JS.glob("*.js")) if "helpCard(" in p.read_text(encoding="utf-8")]
    run = subprocess.run([node, "-e", _JS_PROBE, "--", *files], capture_output=True, text=True, timeout=60, check=True)
    return json.loads(run.stdout)


def _cards() -> list[tuple[str, str, list, str]]:
    static = [(i, c["sentence"], [(a, b, k[0] if k else "") for a, b, k in rows], c["guide"]) for i, c in _static_cards().items() for rows in c["lists"]]
    cards = static + [(f"{c['file']} {c['id']}", str(c["sentence"]), [(*r, "")[:3] for r in c["rows"]], c["guide"]) for c in _js_cards()]
    #: A card says a thing by its key in the names table (L-general-8600): judged as it is read.
    return [(n, names.fill(s), [(names.fill(str(a)), names.fill(str(b)), k) for a, b, k in rows], names.fill(g)) for n, s, rows, g in cards]


def test_every_help_card_is_a_sentence_and_four_short_rows() -> None:
    cards = _cards()
    assert len(cards) > 150, "the cards were not found: has the markup moved?"
    bad = []
    for name, sentence, rows, _guide in cards:
        words = _words(sentence) + sum(_words(a) + _words(b) for a, b, _ in rows)
        if words > CARD_WORDS:
            bad.append(f"{name}: {words} words, the card holds {CARD_WORDS}")
        if not sentence or _sentences(sentence) > 1 or _words(sentence) > SENTENCE_WORDS:
            bad.append(f"{name}: opens with one sentence of {SENTENCE_WORDS} words at most, saying what it is for: {sentence[:60]!r}")
        if len(rows) > CARD_ROWS:
            bad.append(f"{name}: {len(rows)} rows, the card holds {CARD_ROWS}")
        for lead, text, _key in rows:
            if _words(lead) > LEAD_WORDS or _words(text) > ROW_WORDS:
                bad.append(f"{name}: row {lead!r} is {_words(lead)} + {_words(text)} words, {LEAD_WORDS} + {ROW_WORDS} at most")
            if ";" in text or "(" in text:
                bad.append(f"{name}: row {lead!r} has a semicolon or a bracket: two rows, or the Guide's")
    assert not bad, "docs/DESIGN.md, Words. What does not fit belongs in the Guide topic:\n" + "\n".join(bad)


def test_nothing_else_is_in_a_help_card() -> None:
    odd = {i: c["rest"][:80] for i, c in _static_cards().items() if c["rest"]}
    assert not odd, f"more than a sentence and its rows: {odd}"
    typed = {i: c["kbd"] for i, c in _static_cards().items() if any("data-keys=" not in k for k in c["kbd"])}
    assert not typed, f"a key typed by hand: name its action in data-key, or leave it to the Guide: {typed}"
    hand = [p.name for p in sorted(JS.glob("*.js")) if re.search(r"""["']help-body hidden""", p.read_text(encoding="utf-8")) and p.name != "menus-help.js"]
    assert not hand, f"a help card built by hand: use helpCard (menus-help.js): {hand}"


def test_every_key_shown_is_read_from_the_shortcut_table() -> None:
    table = (JS / "settings-wiring.js").read_text(encoding="utf-8")
    table = table[table.index("const DEFAULT_SHORTCUTS = {"):]
    known = set(re.findall(r"^  (\w+): \{", table[: table.index("\n};")], re.M))
    assert "newNote" in known
    missing = {(name, key) for name, _s, rows, _g in _cards() for *_x, key in rows if key and key not in known}
    assert not missing, missing


def test_more_in_the_guide_lands_on_a_heading_that_exists() -> None:
    bad = []
    for name, _s, _r, guide in _cards():
        if name in SIGNED_OUT:
            assert not guide, f"{name} is shown before the notebook is open: the Guide is not"
            continue
        topic, _, heading = guide.partition("#")
        if topic not in _TOPICS:
            bad.append(f"{name}: no Guide topic {topic!r}")
        elif heading and heading not in help_page.headings(_TOPICS[topic]["page"]):
            bad.append(f"{name}: {topic} has no heading {heading!r}, it has {help_page.headings(_TOPICS[topic]['page'])}")
    assert not bad, "\n".join(bad)


def test_the_guide_is_pages_not_paragraphs() -> None:
    bad = []
    for topic in HELP_TOPICS:
        name, blocks = topic["id"], topic["page"].split("\n")
        if _sentences(blocks[0]) > 2 or blocks[0].startswith(("- ", "## ")):
            bad.append(f"{name}: opens with one or two sentences, then lists")
        if any(line and not line.startswith(("- ", "## ")) for line in blocks[1:]):
            bad.append(f"{name}: a second paragraph")
        if len(topic["body"]) > PAGE_HEADED_FROM and len(help_page.headings(topic["page"])) < 2:
            bad.append(f"{name}: {len(topic['body'])} characters and under two headings")
        run = 0
        for line in blocks[1:]:
            run = 0 if line.startswith("## ") else run + 1
            if run > PAGE_LINES:
                bad.append(f"{name}: over {PAGE_LINES} lines under one heading")
                break
        bad += [f"{name}: {_words(line)} words in one line: {line[:60]}" for line in blocks[1:] if _words(line) > PAGE_LINE_WORDS + 1]
    assert not bad, f"{len(bad)}:\n" + "\n".join(bad)


def test_a_tooltip_is_a_phrase() -> None:
    bad = []
    for path in _surfaces():
        for text in re.findall(r'(?<![\w-])title="([^"]+)"', path.read_text(encoding="utf-8")):
            if _words(html.unescape(text)) > TITLE_WORDS:
                bad.append(f"{path.name}: {text[:90]}")
    for path in sorted(JS.glob("*.js")):
        for text in re.findall(r"""\btitle(?: = |: )"([^"\n]+)\"""", path.read_text(encoding="utf-8")):
            if _words(text) > TITLE_WORDS:
                bad.append(f"{path.name}: {text[:90]}")
    assert not bad, f"a title is one short phrase, {TITLE_WORDS} words at most:\n" + "\n".join(bad)


def test_a_line_of_help_in_place_is_a_line() -> None:
    """A hint, a muted line or an empty state under a control: up to two sentences, never a paragraph."""
    bad = []
    for path in _surfaces():
        text = re.sub(r"<!--.*?-->", "", path.read_text(encoding="utf-8"), flags=re.S)
        for start in re.finditer(r'<(p|small)\b[^>]*class="[^"]*\b(?:muted|hint|setting-hint|empty-line|status)\b[^"]*"[^>]*>', text):
            line = _plain(_element(text, start))
            if _words(line) > HINT_WORDS or _sentences(line) > 2:
                bad.append(f"{path.name}: {_words(line)} words: {line[:80]}")
    assert not bad, f"{HINT_WORDS} words and two sentences at most, the rest behind the '?' or in the Guide:\n" + "\n".join(bad)
