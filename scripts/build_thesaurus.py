"""Build src/tessellate/data/thesaurus.json from Princeton WordNet 3.0 (L-general-682).

    python scripts/build_thesaurus.py <wordnet dict folder>

WordNet's licence (a BSD-style grant, kept in the file's `licence` key) allows this
use. The table is small on purpose: one-word synonyms only, from senses the tagged
corpus has seen at least once (so "bank" holds "depository" and "cant", not its
rarest senses), for words the corpus has seen too. Run it again only to change
the rules; the file is checked in.
"""

from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path

#: A word keeps at most this many synonyms, most used sense first.
MAX_PER_WORD = 6
MIN_LEN = 3
LICENCE = (
    "WordNet 3.0 Copyright 2006 by Princeton University. All rights reserved. Permission to use, copy, "
    "modify and distribute this software and database and its documentation for any purpose and without "
    "fee or royalty is hereby granted, provided that the copyright notice and this permission notice "
    "appear in all copies. https://wordnet.princeton.edu/license-and-commercial-use"
)


def _senses(folder: Path) -> dict[tuple[str, int], int]:
    """(lemma, synset offset) to tagged count, from index.sense."""
    out: dict[tuple[str, int], int] = {}
    for line in (folder / "index.sense").read_text(encoding="utf-8").splitlines():
        key, offset, _number, count = line.split()
        out[(key.split("%")[0].lower(), int(offset))] = int(count)
    return out


def build(folder: Path) -> dict[str, list[str]]:
    counts = _senses(folder)
    #: Words the tagged corpus has met in any sense: the everyday ones.
    common = {w for (w, _offset), count in counts.items() if count > 0}
    pool: dict[str, list[tuple[int, str]]] = defaultdict(list)
    for name in ("noun", "verb", "adj", "adv"):
        for line in (folder / f"data.{name}").read_text(encoding="utf-8").splitlines():
            if line.startswith("  "):
                continue
            head = line.split("|")[0].split()
            offset, size = int(head[0]), int(head[3], 16)
            words = [head[4 + 2 * i].lower().split("(")[0] for i in range(size)]
            words = [w for w in dict.fromkeys(words) if w.isalpha() and len(w) >= MIN_LEN]
            used = {w: counts.get((w, offset), 0) for w in words}
            if not any(used.values()):
                continue
            for word in words:
                for other in words:
                    if other != word:
                        pool[word].append((-max(used[word], 1) * 1000 - used[other], other))
    table: dict[str, list[str]] = {}
    for word, rows in pool.items():
        if word not in common:
            continue
        ranked = [other for _score, other in sorted(rows) if other in common]
        if ranked:
            table[word] = list(dict.fromkeys(ranked))[:MAX_PER_WORD]
    return table


if __name__ == "__main__":
    table = build(Path(sys.argv[1]))
    target = Path(__file__).resolve().parents[1] / "src" / "tessellate" / "data" / "thesaurus.json"
    target.write_text(json.dumps({"licence": LICENCE, "words": dict(sorted(table.items()))}, separators=(",", ":")), encoding="utf-8")
    print(len(table), "words,", target.stat().st_size, "bytes")
