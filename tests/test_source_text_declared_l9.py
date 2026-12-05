"""A new test that greps a source file must say why behaviour cannot be asserted (L-general-9).

Reads source text because: this is the lint that finds such tests, so it reads
`tests/` itself. The seed is the files that predate the rule; it only shrinks.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import source_text_tests as stt  # noqa: E402


def test_a_new_source_text_test_declares_why():
    missing = stt.undeclared()
    assert not missing, (
        f"{missing} read source text. Add `{stt.PHRASE} ...` to the module docstring (what behaviour "
        "cannot be asserted, and why), or assert the behaviour instead."
    )


def test_the_seed_only_lists_files_that_still_read_source():
    seed = json.loads(stt.SEED.read_text(encoding="utf-8"))
    #: Built once: inside the comprehension it rescanned every test file per seed entry.
    found = set(stt.source_text_tests())
    gone = [n for n in seed if n not in found]
    assert not gone, f"{gone} no longer read source text: remove them from tests/source_text_seed.json (python scripts/source_text_tests.py --seed)"


def test_the_gate_prints_the_count():
    assert "source_text_tests.py" in (ROOT / "scripts" / "gate.sh").read_text(encoding="utf-8")
