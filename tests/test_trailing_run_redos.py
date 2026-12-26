"""Source text: a pattern that is slow only on a long run is found by its shape, not by running it.

Taking the end off typed text stays quick on a long run of the same signs (CodeQL, 2026-12-26).

`re.sub(r"[?.!]+$", "", text)` reads a run that is not at the end again from each of its places: a
question with 40,000 tabs in it took 7.6 s. `str.rstrip`, or a look-behind that lets the run start
only once, reads it one time.
"""

import re
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parents[1] / "src" / "tessellate"
#: A pattern, or one side of its `|`, that is only "a run of these signs, then the end".
OPEN_RUN = re.compile(r"""(?:["|]|\(\?:)\[(?:\\.|[^\]\\\n])+\]\+(?:\\s\*)?\$["|)]""")
#: The words it is told in, not run.
TOLD = {"query.py": 1}


def test_no_pattern_is_a_bare_run_to_the_end():
    found = {}
    for path in SRC.rglob("*.py"):
        if "vendor" not in path.parts and (hits := OPEN_RUN.findall(path.read_text(encoding="utf-8"))):
            found[path.name] = len(hits)
    assert found == TOLD


@pytest.mark.parametrize("line", ['re.sub(r"[?.!\\s]+$", "", x)', 'compile(r"now|[?.!]+$")', 'sub("(?:[.]+$)", x)'])
def test_the_check_sees_one(line):
    assert OPEN_RUN.search(line)


@pytest.mark.parametrize("line", ['r"^[0-9a-f]+$"', 'r"(?<![?.!])[?.!]+$"', 'r"[:;=][)(]+$"'])
def test_the_check_lets_a_bounded_run_by(line):
    assert not OPEN_RUN.search(line)


def test_a_question_reads_the_same_with_its_end_off():
    from tessellate.ai import app_howto

    assert app_howto.asked("how do I  run\ta skill ?! ") == ("how", "run a skill")
    assert app_howto.asked("run the skill.") == ("use", "skill")
    assert app_howto.asked("how do I x" + "\t" * 200_000 + "y") == ("how", "x y")
