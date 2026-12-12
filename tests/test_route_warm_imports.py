"""The route warm thread's imports must not pay for work that only a handler needs (L-world-class-950).

`_LazyRouters.load_all` imports every router module while the first requests
arrive, so each import-time cost there is a stall for them. Two were found by
`-X importtime` and cProfile and moved to first use: `composer_jokes` stemmed
its context tags at import, which built the 87,000-word spelling-variant table
(about 0.1 s), and `timetravel` imported numpy at the top. A fresh interpreter
is the only honest check: numpy stays in `sys.modules` once any earlier test
imported it.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

_SRC = """
import sys
from tessellate.api.app import ROUTER_ROWS
for row in ROUTER_ROWS:
    row.router()
from tessellate.ai import variants
print("numpy" in sys.modules, variants.pairs.cache_info().currsize)
"""


def test_importing_every_router_builds_neither_the_spelling_table_nor_numpy():
    env = {**os.environ, "PYTHONPATH": str(ROOT / "src")}
    out = subprocess.run([sys.executable, "-c", _SRC], capture_output=True, text=True, cwd=ROOT, env=env, check=True)
    numpy_loaded, table_built = out.stdout.split()[-2:]
    assert numpy_loaded == "False"
    assert table_built == "0"


def test_the_context_stems_are_still_the_stems_of_the_context_tags():
    from tessellate.ai import composer, composer_jokes
    from tessellate.ai.composer_digest_sentences import CONTEXT_TAGS

    assert composer_jokes.context_stems() == frozenset(composer._stem(t) for t in CONTEXT_TAGS)  # noqa: SLF001
    assert composer_jokes.only_context(["jokes"])
