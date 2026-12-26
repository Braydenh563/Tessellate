"""Build the picker's emoji table, `frontend/vendor/emoji/emoji.json`, from emojibase-data.

    npm pack emojibase-data@18.0.0 && tar xzf emojibase-data-18.0.0.tgz
    python scripts/build_emoji_data.py package/

The owner, 2026-12-21: "expand the icons and symbols and emojis". The picker
had 429 hand-written emoji; this writes every fully-qualified emoji up to
Unicode emoji 15.0 (the newest version Windows 11, macOS and Noto all draw;
a newer one shows as an empty box), in CLDR's ten groups minus "component",
each with its CLDR name, its keywords, GitHub's `:shortcode:` names and,
where it takes one, its five skin tones. The file is fetched by the lazy
picker on first open (icon-picker.js), never at boot.

One row is `[glyph, name, keywords, shortcodes, tones]`. `tones` is 1 when the
tone goes after the first code point (the browser builds the five), a list of
five glyphs when it does not (two people holding hands), and absent for none.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "frontend" / "vendor" / "emoji"
NEWEST = 15.0
TONES = ["\U0001f3fb", "\U0001f3fc", "\U0001f3fd", "\U0001f3fe", "\U0001f3ff"]

#: CLDR's groups, as the picker heads them; "component" (bare tones, hair) is not offered.
GROUPS = [
    (0, "smileys", "Smileys and emotion"),
    (1, "people", "People and body"),
    (3, "nature", "Animals and nature"),
    (4, "food", "Food and drink"),
    (5, "travel", "Travel and places"),
    (6, "activities", "Activities"),
    (7, "objects", "Objects"),
    (8, "symbols", "Symbols"),
    (9, "flags", "Flags"),
]

#: **Everyday words** (owner, 2026-10-17: the folded hands "should be both high
#: five and pray"), moved here from icon-picker.js's alias table, keyed by the
#: CLDR name. CLDR's own keywords cover most; these are the words it lacks.
EXTRA_WORDS = {
    "folded hands": "pray prayer please thanks thank you high five namaste hope beg",
    "handshake": "deal agree agreement shake hands partnership",
    "flexed biceps": "strong strength muscle gym flex power",
    "face with tears of joy": "lol laugh laughing funny haha crying laughing",
    "rolling on the floor laughing": "rofl lmao lol laugh funny",
    "loudly crying face": "sob sad cry crying tears upset",
    "crying face": "sad cry tear tears upset",
    "face screaming in fear": "scream scared shocked omg fear horror",
    "smiling face with sunglasses": "cool chill sunglasses awesome",
    "thinking face": "hmm think wondering ponder",
    "winking face": "wink flirt joke",
    "thumbs up": "like yes approve good ok agree",
    "thumbs down": "dislike no bad disapprove",
    "clapping hands": "applause clap bravo well done congrats",
    "waving hand": "hello hi bye wave goodbye",
    "OK hand": "okay perfect fine good",
    "victory hand": "peace two fingers win",
    "raised hand": "stop wait hand high five",
    "party popper": "celebrate celebration congrats party tada",
    "birthday cake": "birthday cake party dessert",
    "fire": "hot flame lit burn trending",
    "sparkles": "magic shiny new clean glitter",
    "glowing star": "star shine favourite favorite",
    "hundred points": "100 perfect score full marks",
    "light bulb": "idea lightbulb light bulb tip",
    "pile of poo": "poop poo crap shit",
    "skull": "dead death danger spooky",
    "rocket": "launch ship fast startup",
    "tick button": "done tick check complete yes correct",
    "tick": "done tick check complete yes correct",
    "cross mark": "no wrong x cancel delete",
    "warning": "caution alert danger careful",
    "collision": "boom bang crash explosion",
    "eyes": "look see watching looking",
}

#: Shortcodes the document editor offered before GitHub's table was the source.
EXTRA_CODES = {"face with monocle": "face_with_monocle", "blue circle": "blue_circle"}


def toned(glyph: str, tone: str) -> str:
    """The rule the browser repeats: the tone after the first code point, in place of a variation selector."""
    rest = glyph[1:]
    return glyph[0] + tone + (rest[1:] if rest.startswith("\ufe0f") else rest)


def row(item: dict, codes: dict) -> list:
    glyph = item["emoji"]
    #: One copy of each word, none the name already holds: the search matches word by word.
    named = set(item["label"].lower().split())
    words = []
    for word in " ".join([*item.get("tags", []), EXTRA_WORDS.get(item["label"], "")]).lower().split():
        if word not in named and word not in words:
            words.append(word)
    words = " ".join(words)
    names = codes.get(item["hexcode"], [])
    names = [names] if isinstance(names, str) else list(names)
    if item["label"] in EXTRA_CODES:
        names.append(EXTRA_CODES[item["label"]])
    out = [glyph, item["label"], words, " ".join(names)]
    tones = [s["emoji"] for s in item.get("skins", []) if isinstance(s.get("tone"), int)]
    if len(tones) == 5:
        out.append(1 if tones == [toned(glyph, t) for t in TONES] else tones)
    while out and out[-1] in ("", None):
        out.pop()
    return out


def build(package: Path) -> dict:
    data = json.loads((package / "en-gb" / "data.json").read_text(encoding="utf-8"))
    codes = json.loads((package / "en" / "shortcodes" / "github.json").read_text(encoding="utf-8"))
    version = json.loads((package / "package.json").read_text(encoding="utf-8"))["version"]
    groups = []
    for number, key, label in GROUPS:
        items = sorted(
            (x for x in data if x.get("group") == number and x.get("version", 99) <= NEWEST),
            key=lambda x: x["order"],
        )
        groups.append({"key": key, "label": label, "items": [row(x, codes) for x in items]})
    return {"source": f"emojibase-data {version}, emoji {NEWEST}", "groups": groups}


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print(__doc__)
        return 2
    package = Path(argv[1])
    table = build(package)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "emoji.json").write_text(json.dumps(table, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    (OUT / "LICENSE").write_text((package / "LICENSE").read_text(encoding="utf-8"), encoding="utf-8")
    count = sum(len(g["items"]) for g in table["groups"])
    print(f"{count} emoji in {len(table['groups'])} groups, {(OUT / 'emoji.json').stat().st_size} bytes")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
