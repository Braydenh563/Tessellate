"""Split the suite into parallel CI legs by test file (OPEN W24, CI time 1109).

`pytest --shard 2/3` collects the files of the second of three legs and does not import the rest (each worker imports
every file it collects: half of them per leg halves that). The split is by file, so a module-level cache (the overlay
hours, the source-file cache) is built in one leg only, and it is a pure function of the files on disk and
`shard_times.json`, so every xdist worker of a leg picks the same files. Files go to the leg with the least measured
seconds so far, the heaviest first. Not named `test_*.py` on purpose, as `_app_js.py`."""

from __future__ import annotations

import json
import re
from pathlib import Path

#: Seconds a test costs when its file is not in `WEIGHTS` (a new or renamed file).
DEFAULT_PER_TEST = 0.2

#: Measured seconds by file. Rewritten from a run's junit file: `python scripts/ci_durations.py junit.xml --write`.
TIMES = Path(__file__).with_name("shard_times.json")
WEIGHTS: dict[str, float] = json.loads(TIMES.read_text(encoding="utf-8"))

_TEST = re.compile(r"^\s*(?:async\s+)?def test_", re.M)


#: Files that stay together in the first leg: the ratchets that read the whole tree (and are checked serially on a
#: developer's machine) and the timing budgets, which a leg of unrelated heavy files would only make noisier.
def together(name: str) -> bool:
    return "ratchet" in name or name == "test_budgets.py"


def parse(spec: str) -> tuple[int, int]:
    """`"2/3"` -> (2, 3); anything else is an error, so a typo does not run the whole suite in every leg."""
    try:
        index, count = (int(part) for part in spec.split("/"))
    except ValueError:
        raise ValueError(f"--shard wants i/n, such as 1/2; got {spec!r}") from None
    if not 1 <= index <= count:
        raise ValueError(f"--shard {spec}: i must be from 1 to n")
    return index, count


def assign(counts: dict[str, int], count: int) -> dict[str, int]:
    """File name -> leg (0-based). `counts` is the tests per file."""
    weight = {name: WEIGHTS.get(name, DEFAULT_PER_TEST * n) for name, n in counts.items()}
    load = [0.0] * count
    leg: dict[str, int] = {}
    for name in sorted(n for n in counts if together(n)):
        leg[name] = 0
        load[0] += weight[name]
    for name in sorted((n for n in counts if n not in leg), key=lambda n: (-weight[n], n)):
        target = min(range(count), key=lambda i: (load[i], i))
        leg[name] = target
        load[target] += weight[name]
    return leg


def on_disk(folder: Path) -> dict[str, int]:
    """File name -> its test functions, the estimate for a file with no measured time (parametrised cases not counted)."""
    return {path.name: max(1, len(_TEST.findall(path.read_text(encoding="utf-8")))) for path in folder.rglob("test_*.py")}


def files_of(folder: Path, spec: str) -> frozenset[str]:
    """The names of the test files of the leg `spec` names."""
    index, count = parse(spec)
    return frozenset(name for name, leg in assign(on_disk(folder), count).items() if leg == index - 1)
