"""Source text: the rule is about which files write table DDL, so the source is the thing under test.

LEDGER L-world-class-906 (audit 1028 K26): schema changes have named homes.

The owner kept both schema systems on 2026-11-12 (L794, ARCHITECTURE section 8,
"Which schema path a change takes"). This holds the rule: table and index DDL
(`create_all`, CREATE/ALTER/DROP TABLE or INDEX) is written only by the files
that own a path, so a route, a repository or a feature module cannot grow a
third one.
"""

from __future__ import annotations

import re
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "src" / "tessellate"

#: The migrator, its index step and its permanent-ids rebuild (core), the model file (its docstrings name
#: `create_all`), and the search index, which owns its own FTS5 table in its own
#: file (search/index.py and its store, search/index_store.py, split out of it; not the notes database).
HOMES = {
    "core/database.py",
    "core/database_manager.py",
    "core/database_indexes.py",
    "core/database_ids.py",
    "search/index.py",
    "search/index_store.py",
}

_DDL = re.compile(
    r"\bcreate_all\(|\bCREATE\s+(?:VIRTUAL\s+|UNIQUE\s+)?(?:TABLE|INDEX)\b|\bALTER\s+TABLE\b|\bDROP\s+(?:TABLE|INDEX)\b",
    re.IGNORECASE,
)


def test_schema_ddl_is_written_only_by_its_homes():
    strays = []
    for path in sorted(SRC.rglob("*.py")):
        rel = path.relative_to(SRC).as_posix()
        if rel in HOMES or rel.startswith("ai/common_words"):  # word lists, not DDL
            continue
        text = path.read_text(encoding="utf-8")
        if _DDL.search(text):
            strays.append(rel)
    assert not strays, f"schema DDL outside its homes {sorted(HOMES)}: {strays}"


def test_the_homes_still_exist():
    missing = [h for h in sorted(HOMES) if not (SRC / h).exists()]
    assert not missing, missing
