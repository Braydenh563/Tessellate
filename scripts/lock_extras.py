"""Regenerate requirements/extras/<id>.txt: one universal hashed lock per pip extra (L-world-class-691).

    uv pip compile ... --universal --generate-hashes   (needs uv, and the network)

Each lock is resolved against requirements.txt (extras stripped) plus
`EXTRA_BOUNDS`, the same constraints `core/extras._run_install` gives pip, so a
base package stays inside the range requirements.txt allows. The install then
runs `pip install --require-hashes --no-deps -r <lock>`. Rerun after changing
requirements.txt, `EXTRA_BOUNDS` or an extra's `packages`.
"""

from __future__ import annotations

import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from tessellate.core import extras  # noqa: E402

OUT = ROOT / "requirements" / "extras"
#: The oldest Python the app supports (CI still runs 3.11); `--universal` covers every platform and later Python.
PYTHON = "3.11"
#: After a rerun, drop the documents lock's `soupsieve==2.x ; python_full_version < '3.11.5'` entry: every
#: 2.x has open advisories and the fixed ones need 3.11.5 (tests/test_soupsieve_patched_1213.py).


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    constraints = extras._constraints_copy(ROOT / "requirements.txt")
    try:
        with tempfile.TemporaryDirectory() as tmp:
            for extra in extras.EXTRAS:
                if extra.kind != "pip":
                    continue
                source = Path(tmp) / f"{extra.id}.in"
                source.write_text("\n".join(extra.packages) + "\n", encoding="utf-8")
                subprocess.run(  # noqa: S603  # fixed args, no shell
                    ["uv", "pip", "compile", "-q", str(source), "-c", str(constraints), "--universal",
                     "--generate-hashes", "--python-version", PYTHON, "--no-header",
                     "--custom-compile-command", "python scripts/lock_extras.py",
                     "-o", str(OUT / f"{extra.id}.txt")],
                    check=True,
                )
    finally:
        constraints.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
