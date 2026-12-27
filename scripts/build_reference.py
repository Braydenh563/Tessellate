"""Build the offline shelves: src/tessellate/data/dictionary.shelf and reference.shelf.

    python scripts/build_reference.py <folder>

`<folder>` holds `wordnet/` (Princeton WordNet 3.0's dict files), `simple.parquet` (Simple English Wikipedia, the
wikimedia/wikipedia 20231101.simple dataset) and `countries.json` (Wikidata: capital, currency, language, continent,
population). Needs pyarrow, which the app does not. The shelves are checked in; run this again only to change a rule.
`--mend` in place of the folder takes what a changed rule leaves out from the checked-in reference.

Licences travel inside each file (`about`) and in docs/THIRD_PARTY.md: WordNet's own, CC BY-SA 4.0 for the Wikipedia
openings (cut to their first sentences, otherwise as written), CC0 for Wikidata.
"""

from __future__ import annotations

import collections
import functools
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from build_thesaurus import LICENCE as WORDNET_LICENCE  # noqa: E402
from tessellate.core import shelf  # noqa: E402

DATA = ROOT / "src" / "tessellate" / "data"
#: A word is in when this many everyday words are used more, or WordNet's tagged texts hold it.
WORD_RANK = 55000
SENSES = 3
#: A thing with a dictionary entry ("osmosis") outranks a place or a person named as often.
CONCEPT = 30
#: Articles kept, by how much of the encyclopedia names them; the first of them get a longer opening.
ARTICLES = 14500
LONG_FIRST = 5000
LONG, SHORT = 620, 330
#: States Wikidata still lists as sovereign that are history.
GONE = frozenset({"Estado Novo", "Fourth Brazilian Republic", "Second Brazilian Republic", "Kangar Union", "Kingdom of Great Britain", "Russian Empire"})
#: Things people study or ask of that the encyclopedia itself seldom names, or names without the brackets of the title.
ALWAYS = (
    "opportunity cost", "ohm's law", "blockchain", "derivative (mathematics)", "python (programming language)", "java (programming language)", "function (mathematics)",
    "bacteria", "comparative advantage", "confirmation bias", "cognitive dissonance", "stoicism", "existentialism", "utilitarianism", "big o notation", "version control", "git (software)",
    "mercury (planet)", "mercury (element)", "jaws (movie)", "seal (mammal)", "variable (mathematics)", "variable (programming)", "set (mathematics)", "matrix (mathematics)", "vector (physics)",
    "slope", "logarithm", "trigonometry", "mitosis", "meiosis", "homeostasis", "stoichiometry", "thesis statement", "imposter syndrome", "compound interest", "index fund", "supply and demand",
)
PARTS = {"noun": "noun", "verb": "verb", "adj": "adjective", "adv": "adverb"}


def _word_senses(folder: Path) -> tuple[dict, dict, dict]:
    counts = {}
    for line in (folder / "index.sense").read_text(encoding="utf-8").splitlines():
        key, offset, number, count = line.split()
        counts[(key.split("%")[0].lower(), int(offset))] = (int(count), int(number))
    letters = {"n": "noun", "v": "verb", "a": "adj", "r": "adv"}
    senses, words, opposite = collections.defaultdict(list), {}, {}
    for part in PARTS:
        for line in (folder / f"data.{part}").read_text(encoding="utf-8").splitlines():
            if line.startswith("  "):
                continue
            head, gloss = line.split("|", 1)
            p = head.split()
            offset, size = int(p[0]), int(p[3], 16)
            said = [re.sub(r"\(.*?\)", "", p[4 + 2 * i]) for i in range(size)]
            words[(part, offset)] = said
            pointers = p[5 + 2 * size:5 + 2 * size + 4 * int(p[4 + 2 * size])]
            for sign, target, kind, ends in zip(*[iter(pointers)] * 4):
                if sign == "!":
                    opposite[(part, offset, int(ends[:2], 16))] = (letters[kind], int(target), int(ends[2:], 16))
            meaning = re.split(r';\s*"', gloss.strip())[0].strip()
            shown = re.findall(r'"([^"]+)"', gloss)
            for i, word in enumerate(said):
                count, number = counts.get((word.lower(), offset), (0, 99))
                stem = word.lower().replace("_", " ")[:4]
                senses[word.lower()].append((-count, number, part, meaning, next((s for s in shown if stem in s.lower()), ""), offset, i + 1, word))
    return senses, words, opposite


def dictionary(folder: Path) -> list[tuple[str, object]]:
    rank = {line.split()[0].lower(): i for i, line in enumerate((ROOT / "frontend/vendor/spelling/frequency.txt").read_text(encoding="utf-8").splitlines()) if line.strip()}
    plain = set((ROOT / "frontend/vendor/wordlist/en.txt").read_text(encoding="utf-8").split())
    senses, words, opposite = _word_senses(folder)
    out = []
    for word, rows in sorted(senses.items()):
        name = word.replace("_", " ")
        rows = sorted(r for r in rows if not r[7][:1].isupper())
        used = -sum(r[0] for r in rows)
        place = rank.get(name, len(rank))
        #: A rare word is the one most often looked up ("serendipity"), so it is in with its first meaning; its -ly and -ness forms are not.
        rare = WORD_RANK <= place < len(rank) and not name.endswith(("ly", "ness", "ing", "ed", "ability", "er", "ers"))
        known = used > 0 if " " in name else used > 0 or name in plain and (place < WORD_RANK or rare)
        if not rows or not known or not re.fullmatch(r"[a-z][a-z' -]*", name):
            continue
        entry = []
        for _count, _number, part, meaning, example, offset, position, _word in rows[:1 if rare and not used else SENSES]:
            same = [w.replace("_", " ") for w in words[(part, offset)] if w.lower() != word][:4]
            back = opposite.get((part, offset, position))
            entry.append([PARTS[part], meaning[:170], example if len(example) <= 90 else "", same, words[back[:2]][back[2] - 1].replace("_", " ") if back else ""])
        out.append((name, entry))
    return out


_JUNK = re.compile(
    r"^(?:\d|january|february|march|april|may|june|july|august|september|october|november|december|list of |timeline of |deaths in |births in |lists? )"
    r"|\((?:disambiguation|surname|given name|name)\)$| county\b|^.{1,2}$", re.I)
_NOT_ONE = re.compile(r"\b(?:may|can|could|might) (?:also )?(?:refer|mean)\b[^.]{0,40}:|is the name of|may refer to|can mean", re.I)
_CAUSE = re.compile(r"\b(?:because|caused by|causes?|due to|works? by|is made (?:of|by)|happens? when|formed (?:when|by)|used (?:to|for))\b", re.I)
#: A sentence whose figure was a template the dump leaves out: "It is about high.", "an area of .", "born in , France".
_HOLE = re.compile(r"\b(?:about|around|over|nearly|almost|approximately|only|measures?|weigh(?:s|ed)?|reach(?:es|ed)?) (?:high|tall|long|wide|deep|away|above|below|square|and|in|from|of|at|to|per)\b(?! (?:the|a|an|which|\w+ing)\b)"
                   r"|\b(?:area|total|population|length|height|elevation|distance|depth|speed|size|value) of\s*[.,;]|\b(?:about|approximately)\s*[.,;]|\(\s*[,;)]|\(as in\)|,\s*,", re.I)
#: What is measured, then the word that comes before a figure, and no figure: "Some large males weigh over."
_SIZED = (r"\b(?:weigh\w*|measur(?:e|es|ing|ed)|grow\w*|reach\w*|runs?|sizes?|heights?|lengths?|depths?|weight|width|wingspan|speeds?|temperatures?|distances?|areas?|surface|elevations?|population|diameter|radius|winds|deeper|longer|taller|higher|wider|heavier|faster|lower|tall|long)"
          r"(?: \w+){0,4} (?:over|about|around|than|up to|of|between|approximately|nearly|almost|roughly|only|at least)\s*[.,;)]")
_NO_FIGURE = re.compile(
    _SIZED + r"|\b(?:from to|between and|less than per|more than per|of per)\b|\bup to\s*[.,;)]|\bup to (?:tall|long|high|wide|deep|in (?:length|height|weight|diameter)|by)\b"
    r"|^(?:It|At [^.]{4,30}, it|The [\w ]{3,40}?) is (?:long|wide|deep|high|tall)(?: and (?:long|wide|deep|high|tall))?\.$|\bareas?(?: \w+){0,3} is\s*[.,]", re.I)
#: A foreign or drawn word the dump leaves out: "comes from the, meaning sphere", "often written as or.", "" is the ancient Greek word for ...
_NO_WORD = re.compile(
    r"\b(?:from|as|called|named|like|by|of|in|pron\.) (?:the|or|and|an)\s*[.,;)](?!\w)|\b(?:symbolized|written|known|is|was) (?:as |by )?or\s*[.,;)]|\bsuch as,? and\b|, at, (?:on|at|though)\b|\bin; in\b|\b(?:is|was) an? that\b|\bmeaning \W*$|\bknown as\s*[,.]"
    r"|(?:^|[\s(])[\"“]\s*[\"”](?=[\s.,;)]|$)")
#: Who holds a place today is out of date before the shelf is built.
_PLACE = r"(?:president|prime minister|premier|chancellor|king|queen|monarch|emperor|pope|mayor|governor|leader|head|chair\w*|ceo|minister|secretary|coach|manager|captain|champions?|holders?)\b"
_WHO_NOW = re.compile(rf"\b(?:is|are|as|serving) (?:[^.]{{0,60}} )?(?:current|incumbent|present)(?:ly)? (?:[\w-]+ ){{0,4}}?{_PLACE}|\b(?:the|its|\w+'s) (?:current|incumbent|present) (?:[\w-]+ ){{0,4}}?{_PLACE}[^.]* (?:is|are)\b", re.I)
_WRITTEN = "November 2023"
#: Openings that say what a thing is and would go with the word they lost.
_MENDED = ((r"346 kilometres \(235 statute miles\)", "346 kilometres (215 miles)"), (r"\); shortened in Chinese as or, also known", "), also known"), (r"lies between and, just under north", "lies north"), (r"^, also known as, is ", "It is "), (r"^The, (?:abbreviated|shortened) as,? ", "The, "))


def _sound(sentences: list[str], title: str) -> list[str]:
    """The sentences worth keeping: none with its figure or its word missing, and none on who holds a place now, but for the
    first, which says who somebody is and is dated instead."""
    out = []
    for i, said in enumerate(sentences):
        said = re.sub(r" ?\([^()]*\)", lambda m: "" if _NO_WORD.search(m[0]) else m[0], said)
        said = re.sub(r"^The,(?= \w)", f"The {re.sub('^The ', '', title)},", re.sub(r"^The,(?= (?:is|was) )", f"The {re.sub('^The ', '', title)}", said))
        said = functools.reduce(lambda s, m: re.sub(m[0], m[1], s), _MENDED, said)
        now = _WHO_NOW.search(said) and not re.match(r"An? |For example|.*\bcurrent (?:title|office)\b", said)
        if _NO_FIGURE.search(said) or _NO_WORD.search(said) or i and now:
            continue
        out.append(f"{said.rstrip('.')} (as of {_WRITTEN})." if now and _WRITTEN not in said else said)
    return out


_BREAK = re.compile(r"(?<=[a-z0-9)\]\"”'][.!?])\s+(?=[A-Z\"“])")


def _tidy(text: str) -> str:
    text = re.sub(r"\((?:[\s,;:/]|or|IPA|pronounced|listen|say)*\)", "", text)
    text = re.sub(r"\(\s*[,;]?\s*", "(", text)
    text = re.sub(r"(\b\d{3,4})(\d{1,2} [A-Z][a-z]+ \d{3,4}\))", r"\1 to \2", text)
    text = re.sub(r" ?\((?:Greek|Latin|Arabic|Chinese|Japanese|Russian|Hebrew|Persian|Hindi|Korean|German|French|Spanish|Italian)[:,][^)]*\)", "", text)
    text = re.sub(r"\s+([,.;:)])", r"\1", text)
    return " ".join(text.split())


def _opening(text: str, size: int, title: str) -> str:
    """The article's first sentences, and past them one or two that say why or how."""
    body, rest = [], []
    paragraphs = [p.strip() for p in text.split("\n") if p.strip()]
    lead = True
    for p in paragraphs[:40]:
        heading = len(p) < 60 and not re.search(r"[.!?:]$", p)
        if heading:
            lead = False
        elif re.match(r"^(?:Category|References|Related pages|Other websites)", p):
            break
        else:
            (body if lead else rest).append(_tidy(p))
    said, out = _sound([s for p in body for s in _BREAK.split(p)], title), ""
    for s in said:
        if out and len(out) + len(s) > size:
            break
        if s.endswith((":", ";")) or "ː" in s or not re.search(r"[.!?][\"”')]*$", s):
            continue
        out = f"{out} {s}".strip()
    why = [s for p in rest for s in _BREAK.split(p) if _CAUSE.search(s) and 40 < len(s) < 260 and s.endswith(".") and re.match(r"[A-Z]", s) and not re.match(r"(?:This|These|That|It|They|He|She|However|But|Also|Because)\b", s)]
    head = title.split(" (")[0].split()[-1][:5]
    for s in _sound(["", *(s for s in why if head in s.lower())], title)[1:3]:
        if size == LONG and len(out) + len(s) < size + 160:
            out = f"{out} {s}"
    return out


_PERSON = re.compile(r"\(\s*(?:born|c\.|circa|\d{1,2} \w+|\w+ \d{1,2},|\d{3,4})[^)]*\)|\b(?:was|is) (?:an? |the )?[^.]{0,60}\b(?:queen|king|emperor|painter|composer|writer|scientist|philosopher|leader)\b", re.I)


def also_known(rows: list[tuple[str, object]], named: dict) -> dict[str, str]:
    """Other names for an article: a person's last or only distinct name ("shakespeare"), a title without its brackets."""
    taken, out = {k for k, _v in rows}, {}
    for title, (_said, text) in sorted(rows, key=lambda r: -named.get(r[0], 0)):
        bare = re.sub(r"\s*\(([^)]*)\)$", r" \1", title)
        if bare != title:
            out.setdefault(bare, title)
            out.setdefault(title.split(" (")[0], title)
        words = title.split()
        if 1 < len(words) < 4 and _PERSON.search(text[:260]):
            out.setdefault(words[0] if re.fullmatch(r"[ivx]+", words[-1]) else words[-1], title)
    return {k: v for k, v in out.items() if k not in taken and len(k) > 3}


def reference(folder: Path, everyday: set[str]) -> tuple[list[tuple[str, object]], dict[str, str]]:
    import pyarrow.parquet as pq

    table = pq.read_table(folder / "simple.parquet", columns=["title", "text"]).to_pydict()
    at = {}
    for i, title in enumerate(table["title"]):
        at.setdefault(title.lower(), i)
    kept = folder / "mentions.json"
    if kept.exists():
        named = json.loads(kept.read_text(encoding="utf-8"))
    else:
        found: collections.Counter[str] = collections.Counter()
        for text in table["text"]:
            words = re.findall(r"[\w'’-]+", text[:6000].lower())
            found.update({g for n in range(1, 6) for i in range(len(words) - n + 1) if (g := " ".join(words[i:i + n])) in at})
        named = dict(found)
        kept.write_text(json.dumps(named), encoding="utf-8")
    named.update({t: max(named.get(t, 0), 50) for t in ALWAYS if t in at})
    ranked = []
    for title, count in named.items():
        text = table["text"][at[title]]
        if len(text) < 200 or _JUNK.search(title) or _NOT_ONE.search(text[:200]):
            continue
        ranked.append((count ** 0.6 * min(len(text), 9000) ** 0.6 * (1 + title.count(" ")) * (CONCEPT if title in ALWAYS or title in everyday or title.rstrip("s") in everyday else 1), title))
    ranked.sort(reverse=True)
    rows = []
    for place, (_score, title) in enumerate(ranked[:ARTICLES]):
        text = _opening(table["text"][at[title]], LONG if place < LONG_FIRST else SHORT, title)
        if len(text) > 30:
            rows.append((title, [table["title"][at[title]], text]))
    return sorted(rows), also_known(rows, named)


#: Wikidata's preferred figure is years old for these: it had India behind China. From the UN's World Population Prospects 2024, rounded.
UN_2024 = {
    "India": 1_451_000_000,
    "Nigeria": 232_700_000,
    "Vietnam": 101_000_000,
    "Tanzania": 68_600_000,
    "Kenya": 56_400_000,
    "Uganda": 50_000_000,
    "Sudan": 50_400_000,
    "Iraq": 46_000_000,
    "Uzbekistan": 36_400_000,
    "Ethiopia": 132_100_000,
    "Indonesia": 283_500_000,
    "Niger": 27_000_000,
    "Yemen": 40_600_000,
    "Philippines": 115_800_000,
    "Netherlands": 18_200_000,
    "Mali": 24_500_000,
    "Mozambique": 34_600_000,
    "Zambia": 21_300_000,
    "Malawi": 21_700_000,
    "Canada": 39_700_000,
    "United Kingdom": 69_100_000,
    "Democratic Republic of the Congo": 109_300_000,
}


def mend() -> None:
    """The checked-in reference with the sentences the rules above leave out taken out, for a changed rule and no dump at hand."""
    held = shelf.Shelf(DATA / "reference.shelf")
    rows = []
    for name in held.keys():
        title, text = held.get(name)
        kept = " ".join(_sound(_BREAK.split(text), title))
        if len(kept) > 30:
            rows.append((name, [title, kept]))
    names = {name for name, _row in rows}
    held.about["also"] = {said: name for said, name in held.about["also"].items() if name in names}
    print("reference", shelf.write(DATA / "reference.shelf", rows, held.about), f"{len(rows)} of {len(held.keys())}")


def main() -> None:
    if sys.argv[1:] == ["--mend"]:
        return mend()
    folder = Path(sys.argv[1])
    print("dictionary", shelf.write(DATA / "dictionary.shelf", words := dictionary(folder / "wordnet"), {"source": "WordNet 3.0", "licence": WORDNET_LICENCE}), len(words))
    rows, also = reference(folder, {w for w, _senses in words})
    about = {"source": "Simple English Wikipedia", "url": "https://simple.wikipedia.org/wiki/", "licence": "CC BY-SA 4.0 https://creativecommons.org/licenses/by-sa/4.0/",
             "changed": f"Openings only, {_WRITTEN}.", "also": also}
    print("reference", shelf.write(DATA / "reference.shelf", rows, about), len(rows))
    nations = json.loads((folder / "countries.json").read_text(encoding="utf-8"))
    nations = {k.removeprefix("Kingdom of Denmark") or "Denmark": v for k, v in nations.items() if k not in GONE}
    for name, people in UN_2024.items():
        nations[name]["population"] = people
    (DATA / "countries.json").write_text(json.dumps({"source": "Wikidata, CC0; UN World Population Prospects 2024 for some populations", "countries": nations}, ensure_ascii=False, separators=(",", ":"), sort_keys=True), encoding="utf-8")


if __name__ == "__main__":
    main()
