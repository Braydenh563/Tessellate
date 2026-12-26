"""Regenerate requirements/extras/<id>.txt: one universal hashed lock per pip extra (L-world-class-691).

    uv pip compile ... --universal --generate-hashes   (needs uv, and the network)

Each lock is resolved against requirements.txt (extras stripped) plus
`EXTRA_BOUNDS`, the same constraints `core/extras._run_install` gives pip, so a
base package stays inside the range requirements.txt allows. The install then
runs `pip install --require-hashes --no-deps -r <lock>`. Rerun after changing
requirements.txt, `EXTRA_BOUNDS` or an extra's `packages`.

    python scripts/lock_extras.py --upgrade onnxruntime==1.33.0

redoes only the locks that hold that package, and moves only that package in them
(the weekly check, scripts/check_model_pins.py, uses it for the bundled engine).
"""

from __future__ import annotations

import argparse
import re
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
#: The documents lock's `soupsieve==2.x ; python_full_version < '3.11.5'` entry is dropped after every run: each
#: 2.x has open advisories and the fixed ones need 3.11.5 (tests/test_soupsieve_patched_1213.py).
_OLD_SOUPSIEVE = re.compile(r"^soupsieve==2\.[^\n]*\n(?:[ \t]+[^\n]*\n)*", re.M)


#: Locks installed into one build, one after the other (packaging/bundled_engine.py): the first takes the
#: second's versions, or the app would ship a package the search engine was never tried with.
TOGETHER = {"rapidocr": "semantic"}


def without_old_soupsieve(lock: str) -> str:
    return _OLD_SOUPSIEVE.sub("", lock)


def with_wheel_hashes(lock: str, extra) -> str:  # noqa: ANN001
    """Add the hashes of the wheels an entry takes from its own index: uv resolves against PyPI only."""
    for pin, digests in extra.lock_pins:
        head = re.compile(rf"^{re.escape(pin)} \\\n", re.M)
        added = "".join(f"    --hash=sha256:{digest} \\\n" for digest in digests if digest not in lock)
        lock = head.sub(lambda found, added=added: found[0] + added, lock, count=1)
    return lock


def holding(upgrades: list[str], folder: Path = OUT) -> set[str]:
    """The extras whose lock pins one of `upgrades` (each "name==version")."""
    names = "|".join(re.escape(item.split("==")[0]) for item in upgrades)
    pinned = re.compile(rf"^(?:{names})==", re.M)
    return {path.stem for path in folder.glob("*.txt") if pinned.search(path.read_text(encoding="utf-8"))}


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--upgrade", nargs="*", default=[], metavar="NAME==VERSION")
    upgrades = parser.parse_args(argv).upgrade
    wanted = holding(upgrades) if upgrades else {extra.id for extra in extras.EXTRAS}
    OUT.mkdir(parents=True, exist_ok=True)
    constraints = extras._constraints_copy(ROOT / "requirements.txt")
    try:
        with tempfile.TemporaryDirectory() as tmp:
            for extra in sorted(extras.EXTRAS, key=lambda item: item.id in TOGETHER):
                if extra.kind != "pip" or extra.id not in wanted:
                    continue
                out = OUT / f"{extra.id}.txt"
                source = Path(tmp) / f"{extra.id}.in"
                wanted_lines = [pin for pin, _digests in extra.lock_pins] or extra.packages
                source.write_text("\n".join(wanted_lines) + "\n", encoding="utf-8")
                beside = ["-c", str(OUT / f"{TOGETHER[extra.id]}.txt")] if extra.id in TOGETHER else []
                subprocess.run(  # noqa: S603  # fixed args, no shell
                    ["uv", "pip", "compile", "-q", str(source), "-c", str(constraints), *beside, "--universal",
                     "--generate-hashes", "--python-version", PYTHON, "--no-header",
                     "--custom-compile-command", "python scripts/lock_extras.py",
                     *(part for item in upgrades for part in ("--upgrade-package", item)),
                     "-o", str(out)],
                    check=True,
                )
                out.write_text(with_wheel_hashes(without_old_soupsieve(out.read_text(encoding="utf-8")), extra), encoding="utf-8")
    finally:
        constraints.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
