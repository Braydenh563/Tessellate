"""The mistyped lines the composer is measured on (L-chat-3247).

The owner, 2026-12-22: "also when Ive misspelled things would the composer be able to understand and properly
respond to them all??" Sixty lines of the ten shapes the composer answers, six a shape, over `_anything_eval`'s
notebook and a few notes more. Each has three mistyped versions in `fixtures/typo_lines_3247.json`, made by
`mistyped` below the way the owner mistypes (letters swapped, dropped, doubled, the neighbouring key, words run
together, an apostrophe left out, a real but wrong word) and then frozen, so a later change to the maker moves no
line. A version is right when its answer says what the clean line's says: the same card for an act, and the same
figures, note names and quoted words for an answer (`signature`).

The first three lines of each shape were looked at while the repair was built; the last three are held out.
`PYTHONPATH=src python -m tests._typo_lines` prints the share by shape, open then held.
"""

from __future__ import annotations

import json
import random
import re
from pathlib import Path

from tests import _anything_eval as ev

FIXTURE = Path(__file__).parent / "fixtures" / "typo_lines_3247.json"

#: (key, made, category, tags, content), beside `_anything_eval.NOTES`.
MORE_NOTES = [
    ("shopping", "2026-11-17T10:00", "Life", ["list"], "# Shopping list\n\n- [ ] oat milk\n- [ ] coffee beans\n- [x] rice", []),
    ("packing", "2026-11-12T10:00", "Travel", ["list"], "# Packing list\n\n- [ ] passport\n- [ ] phone charger\n- [ ] rain jacket", []),
    ("mum", "2026-11-13T10:00", "People", ["family"], "# Mum\n\nMum's birthday is on 3 December. She likes orchids and dark chocolate.", []),
    ("car", "2026-11-14T10:00", "Life", ["car"], "# Car service\n\nThe car service is booked for 27 November at 8am with Dave. It costs 320.", []),
    ("gym", "2026-11-19T07:00", "Health", ["gym"], "# Gym log\n\nBench press 60 kg for 5 reps. Squat 85 kg for 5 reps.", []),
    ("wifi", "2026-09-02T10:00", "Life", ["home"], "# Wifi\n\nThe wifi password is plumtree42. The router is in the hallway cupboard.", []),
    ("flat", "2026-11-15T10:00", "Life", ["home"], "# Flats I looked at\n\nThe Carlton flat is 540 a week. The Brunswick flat is 495 a week.", []),
]

#: shape -> six lines; the last three are held out. A pair is (the question before, the follow-on).
LINES: dict[str, list] = {
    "facts": [
        "what is the wifi password", "who owns the Android build", "where is the stats exam",
        "what does mum like", "how much does the car service cost", "what is the budget for the japan trip",
    ],
    "dates": [
        "when is the stats exam", "when did I plant the tomatoes", "what did I write last week",
        "when is mum's birthday", "when does the Harbor app ship", "what notes did I make yesterday",
    ],
    "due": [
        "what is due this week", "what's coming up", "do I have any reminders for the dentist",
        "what reminders do I have", "what's due next week", "when is my passport reminder",
    ],
    "counts": [
        "how many notes do I have", "how many documents do I have", "how many things are on my packing list",
        "how many reminders do I have", "how many boards did I make this month", "how many days until 24 November",
    ],
    "summaries": [
        "summarise my running log", "give me an overview of my japan notes", "what do my notes say about sleep",
        "summarise the Harbor launch plan", "summarise my notes from last week", "tell me about the garden",
    ],
    "comparisons": [
        "compare the Carlton flat with the Brunswick flat", "which flat is cheaper", "difference between the mean and the median",
        "compare my gym log with my running log", "which is heavier, bench press or squat", "is the Carlton flat more than the Brunswick flat",
    ],
    "follow-ons": [
        ("when is the stats exam", "what should I bring"), ("what is the wifi password", "where is the router"),
        ("who owns the Android build", "what about pricing"),
        ("when is the car service", "who is it with"), ("when is mum's birthday", "what does she like"),
        ("what is on my shopping list", "what about my packing list"),
    ],
    "acts": [
        "add bread to my shopping list", "tick off coffee beans on my shopping list", "remind me to call mum tomorrow at 9am",
        "move the Banana bread note to Recipes", "make a note: the float valve is stuck", "delete the Garden note",
    ],
    "calculations": [
        "what is 15% of 240", "convert 5 miles to km", "what is 250 grams in ounces",
        "what's a 20% tip on 84.50", "how many minutes in 3 hours", "what is 84 divided by 7",
    ],
    "guide": [
        "how do I export a note", "how do I change the theme", "where are my archived notes",
        "how do I make a mind map", "how do I attach a file to a note", "how do I restore a deleted note",
    ],
}
OPEN = 3


def lines(half: str | None = None, shapes: tuple[str, ...] = ()) -> list[tuple[str, int, str, str]]:
    """(shape, place, the question before or "", the clean line) of the open half, the held one, or all."""
    out = []
    for shape in shapes or LINES:
        for n, row in enumerate(LINES[shape]):
            if half == "open" and n >= OPEN or half == "held" and n < OPEN:
                continue
            before, line = row if isinstance(row, tuple) else ("", row)
            out.append((shape, n, before, line))
    return out


# --- the maker -------------------------------------------------------------------

_KEYS = ("qwertyuiop", "asdfghjkl", "zxcvbnm")
_BESIDE = {c: (r[i - 1] if i else "") + (r[i + 1] if i + 1 < len(r) else "") for r in _KEYS for i, c in enumerate(r)}
#: A real word typed for another, as the owner's own lines have them ("last weak", "nots from", "cal mum").
REAL_WRONG = {
    "week": "weak", "notes": "nots", "call": "cal", "last": "lats", "where": "were", "from": "form", "list": "lits", "there": "their",
    "bread": "bred", "make": "male", "does": "dose", "when": "then", "much": "must", "many": "may",
    "note": "not", "month": "moth", "days": "das", "how": "who", "file": "fill", "change": "chance", "map": "mat", "other": "over",
}


def _slip(rng: random.Random, word: str) -> str:
    """`word` with one letter swapped, dropped, doubled or hit on the next key."""
    for _ in range(20):
        kind = rng.choice(("swap", "swap", "drop", "drop", "double", "key", "key"))
        i = rng.randrange(1, len(word)) if len(word) > 3 else rng.randrange(len(word))
        if kind == "swap":
            j = max(1, i)
            made = word[: j - 1] + word[j] + word[j - 1] + word[j + 1:]
        elif kind == "drop":
            made = word[:i] + word[i + 1:]
        elif kind == "double":
            made = word[:i] + word[i] + word[i:]
        else:
            made = word[:i] + rng.choice(_BESIDE.get(word[i].lower()) or word[i]) + word[i + 1:]
        if made != word:
            return made
    return word


def mistyped(line: str) -> list[str]:
    """Three versions of `line`: one slip; two slips; and one of a run-together pair, a lost apostrophe or a real
    but wrong word, with a slip beside it."""
    rng = random.Random(f"3247 {line}")
    words = line.split()
    able = [i for i, w in enumerate(words) if w.isalpha() and len(w) >= 3]
    one, two, three = list(words), list(words), list(words)
    i = rng.choice(able)
    one[i] = _slip(rng, one[i])
    for i in rng.sample(able, min(2, len(able))):
        two[i] = _slip(rng, two[i])
    if quoted := [i for i, w in enumerate(words) if "'" in w]:
        three[quoted[0]] = three[quoted[0]].replace("'", "")
        left = able
    elif rng.random() < 0.5 and (wrong := [i for i in able if words[i] in REAL_WRONG]):
        i = rng.choice(wrong)
        three[i] = REAL_WRONG[words[i]]
        left = [k for k in able if k != i]
    else:
        i = rng.choice([k for k in range(len(words) - 1) if words[k].isalpha() and words[k + 1].isalpha()] or [0])
        three[i:i + 2] = [words[i] + words[i + 1]]
        left = [k for k in range(len(three)) if k != i and three[k].isalpha() and len(three[k]) >= 3]
    if left:
        i = rng.choice(left)
        three[i] = _slip(rng, three[i])
    return [" ".join(v) for v in (one, two, three)]


def versions() -> dict[str, list[str]]:
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


# --- the measure -----------------------------------------------------------------

_ASIDE = re.compile(r"“[^”]*”|\"[^\"]*\"")
_FIGURE = re.compile(r"\d[\d,.:]*\d|\d")
_NAME = re.compile(r"\[\[([^\]|]+)|\*\*([^*]+)\*\*")
#: What a card carries that differs from one asking to the next.
_PASSING = frozenset("consent_id id sig token undo expires at ts said question command text_typed asked run_id key source raw read_as input".split())


def _still(value):  # noqa: ANN001, ANN202
    if isinstance(value, dict):
        return {k: _still(v) for k, v in sorted(value.items()) if k not in _PASSING}
    return [_still(v) for v in value] if isinstance(value, list) else value.lower() if isinstance(value, str) else value


def _heard_off(text: str) -> str:
    """The answer without its first paragraph when that only says how the question was read."""
    first, gap, rest = text.partition("\n\n")
    return rest if gap and len(first) < 90 and "“" in first and not _FIGURE.search(_ASIDE.sub(" ", first)) else text


def signature(events: list[dict]) -> dict:
    """What an answer says, without how it says it: the cards, the figures, the note names and the notes it rests on."""
    text = "".join(e.get("delta", "") for e in events if e.get("type") == "answer")
    cards = [_still(e) for e in events if e.get("type") in ("act", "confirm", "navigate", "panel")]
    plain = _ASIDE.sub(" ", text)
    return {
        "cards": cards,
        "figures": sorted(set(_FIGURE.findall(plain))),
        "names": sorted({(a or b).strip().lower() for a, b in _NAME.findall(plain)}),
        "text": text,
        "words": frozenset(w for w in re.findall(r"[a-z]{4,}", _ASIDE.sub(" ", _heard_off(text)).lower())),
    }


#: Two answers that say one thing differ only in the joining words, which are chosen by the question's own text.
ALIKE = 0.6


def same(clean: dict, typed: dict) -> bool:
    if clean["cards"] or typed["cards"]:
        return clean["cards"] == typed["cards"]
    a, b = clean["words"], typed["words"]
    shared = 2 * len(a & b) / (len(a) + len(b)) if a or b else 1.0
    return clean["figures"] == typed["figures"] and clean["names"] == typed["names"] and shared >= ALIKE


def notebook(folder: Path):  # noqa: ANN201
    """(client, session, close) over a new notebook in `folder`, on `_anything_eval`'s day, with no model."""
    import pytest
    from fastapi.testclient import TestClient

    from tessellate.ai import wiring
    from tessellate.core import deps
    from tests._clock import pin_clock
    from tests.fakes import FakeEmbeddingService, FakeOllama

    wiring.register()
    moment = {"now": ev.NOW}
    patch = pytest.MonkeyPatch()
    patch.setenv("TESSELLATE_PARSE_INLINE", "1")
    patch.setenv("TESSELLATE_RUN_DIR", str(folder / "run"))
    patch.setenv("TESSELLATE_DATA_DIR", str(folder / "data"))
    pin_clock(patch, lambda: moment["now"])
    deps.reset_app_state()
    deps.init_app_state(data_dir=folder / "data")
    deps.override_ai(ollama=FakeOllama(running=False), embeddings=FakeEmbeddingService(available=False))
    from tessellate.api.app import create_app

    client = TestClient(create_app())
    session = deps.get_db().session()
    patch.setattr(ev, "NOTES", [*ev.NOTES, *MORE_NOTES])
    ev.build(client, session, moment)

    def close() -> None:
        session.close()
        deps.reset_app_state()
        patch.undo()

    return client, session, close


def ask(client, line: str, before: str = "") -> dict:  # noqa: ANN001
    history = []
    if before:
        history = [{"question": before, "answer": signature(ev.stream(client, before))["text"]}]
    return signature(ev.stream(client, line, history=history))


def run(client, half: str | None = None, shapes: tuple[str, ...] = ()) -> list[dict]:  # noqa: ANN001
    """A row for every mistyped version: its shape, the clean line, what was typed and whether the answer is the same."""
    typed, rows = versions(), []
    for shape, n, before, line in lines(half, shapes):
        clean = ask(client, line, before)
        for version in typed[line]:
            got = ask(client, version, before)
            rows.append({"shape": shape, "held": n >= OPEN, "line": line, "typed": version, "same": same(clean, got), "clean": clean["text"], "got": got["text"],
                         "cards": (clean["cards"], got["cards"])})
    return rows


def table(rows: list[dict]) -> str:
    out = []
    for shape in LINES:
        mine = [r for r in rows if r["shape"] == shape]
        cells = [[r["same"] for r in mine if r["held"] is held] for held in (False, True)]
        out.append(f"{shape:14}" + "".join(f"  {sum(c)}/{len(c)}" if c else "  -" for c in cells))
    held = [[r["same"] for r in rows if r["held"] is h] for h in (False, True)]
    return "\n".join([*out, "all           " + "".join(f"  {sum(c)}/{len(c)}" for c in held)])


def _share(shapes: tuple[str, ...]) -> list[dict]:
    import tempfile

    client, _, close = notebook(Path(tempfile.mkdtemp(prefix="typo-lines-")))
    rows = run(client, shapes=shapes)
    close()
    return rows


def measure(workers: int = 4) -> list[dict]:
    """`run` over every line, the shapes shared between `workers` processes with a notebook each."""
    from concurrent.futures import ProcessPoolExecutor
    from multiprocessing import get_context

    names = list(LINES)
    with ProcessPoolExecutor(workers, mp_context=get_context("spawn")) as pool:
        parts = pool.map(_share, [tuple(names[i::workers]) for i in range(workers)])
        return [row for part in parts for row in part]


def _main() -> None:  # pragma: no cover - the printed table
    import sys

    if "make" in sys.argv:
        FIXTURE.write_text(json.dumps({line: mistyped(line) for *_, line in lines()}, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        return
    rows = measure()
    print(table(rows))
    for r in rows if "-v" in sys.argv else []:
        #: The held half is never printed line by line.
        if not r["same"] and not r["held"]:
            print(f"\n## {r['shape']}: {r['line']}\n   {r['typed']}\n   want {r['clean'][:160]!r}\n   got  {r['got'][:260]!r}")


if __name__ == "__main__":
    _main()
