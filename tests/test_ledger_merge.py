"""Source text: the driver command is read out of the hook that registers it, then a real `git merge` runs it.

LEDGER.md merges by row id (scripts/ledger.py merge, registered by scripts/orient.sh, named in .gitattributes).

Kept by hand until 2026-12-22, a merge that "kept both sides" put closed rows back: these hold the outcome of a real
`git merge`, not of the function alone.
"""

import re
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
ROW = "- [ ] **L-general-{0}** `general` {2}, S: {1}. From a test.\n"
HEAD = "# LEDGER\n\n| general | 0 | {n} | 0 | 0 | 0 | {n} |\n| all | 0 | {n} | 0 | 0 | 0 | {n} |\n\n## Owner calls\n{calls}\n## general\n"


def _text(rows: dict[int, str], calls: dict[int, str] | None = None) -> str:
    asked = "".join(ROW.format(i, title, "owner-call") for i, title in (calls or {}).items())
    return HEAD.format(n=len(rows), calls=asked) + "".join(ROW.format(i, t, "open") for i, t in rows.items())


def _git(repo: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false", *args],
                          cwd=repo, capture_output=True, text=True, check=False)


@pytest.fixture
def merge(tmp_path):
    def run(base: str, ours: str, theirs: str) -> tuple[int, str]:
        ledger = tmp_path / "docs" / "roadmap" / "LEDGER.md"
        ledger.parent.mkdir(parents=True)
        (tmp_path / "scripts").mkdir()
        for name in (".gitattributes", "scripts/ledger.py"):
            (tmp_path / name).write_text((ROOT / name).read_text(encoding="utf-8"), encoding="utf-8")
        command = re.search(r'git config merge\.ledger\.driver "([^"]+)"', (ROOT / "scripts" / "orient.sh").read_text(encoding="utf-8"))
        _git(tmp_path, "init", "-q", "-b", "ours")
        _git(tmp_path, "config", "merge.ledger.driver", command.group(1))
        for branch, text in (("ours", base), ("theirs", theirs), ("ours", ours)):
            _git(tmp_path, "checkout", "-q", *(["-b"] if branch == "theirs" else []), branch)
            ledger.write_text(text, encoding="utf-8")
            _git(tmp_path, "add", ".")
            _git(tmp_path, "commit", "-q", "--allow-empty", "-m", branch)
        done = _git(tmp_path, "merge", "-q", "--no-edit", "theirs")
        return done.returncode, ledger.read_text(encoding="utf-8")

    return run


def test_both_sides_add_and_close_rows(merge):
    base = _text({1: "one", 2: "two", 3: "three"})
    code, text = merge(base, _text({2: "two", 3: "three", 10: "ours new"}), _text({1: "one", 2: "two, reworded", 20: "theirs new"}))
    assert code == 0
    # 1 was closed by ours and 3 by theirs: neither comes back, and the counts are recounted.
    assert sorted(re.findall(r"L-general-(\d+)", text)) == ["10", "2", "20"]
    assert "two, reworded" in text
    assert "| general | 0 | 3 | 0 | 0 | 0 | 3 |" in text


def test_a_row_theirs_turned_into_an_owner_call_moves_to_its_section(merge):
    base = _text({1: "one", 2: "two"})
    code, text = merge(base, _text({1: "one", 2: "two", 3: "three"}), _text({1: "one"}, calls={2: "two"}))
    assert code == 0
    assert text.index("## Owner calls") < text.index("L-general-2") < text.index("## general") < text.index("L-general-3")


def test_a_row_only_ours_moved_keeps_ours(merge):
    base = _text({1: "one"}, calls={2: "two"})
    code, text = merge(base, _text({1: "one", 2: "two, now decided"}), _text({1: "one", 3: "three"}, calls={2: "two"}))
    assert code == 0
    assert text.count("L-general-2") == 1 and "two, now decided" in text
    assert text.index("## general") < text.index("L-general-2")


@pytest.mark.parametrize("ours, theirs", [
    ({1: "one", 5: "ours"}, {1: "one", 5: "another row on the same id"}),
    ({1: "one way"}, {1: "another way"}),
])
def test_what_only_a_person_can_settle_stays_a_conflict(merge, ours, theirs):
    code, text = merge(_text({1: "one"}), _text(ours), _text(theirs))
    assert code == 1
    assert "<<<<<<< " in text and ">>>>>>> " in text


def test_a_moved_row_finds_its_place_after_a_row_ours_gave_a_new_status(merge):
    base = _text({1: "one", 2: "two"})
    ours = _text({1: "one", 2: "two"}).replace("`general` open, S: one", "`general` partly, S: one")
    code, text = merge(base, ours, _text({1: "one", 2: "two, reworded"}))
    assert code == 0
    assert text.index("L-general-1") < text.index("L-general-2") and "two, reworded" in text and "partly, S: one" in text


def test_a_row_is_placed_by_its_neighbours_id_not_its_status(merge):
    """Ours had made 4 partly, theirs reworded 5 below it: 5 found no place and the whole file got conflict markers."""
    base = _text({1: "one", 4: "four", 5: "five"})
    code, text = merge(base, base.replace("`general` open, S: four", "`general` partly, S: four"), _text({1: "one", 4: "four", 5: "five, reworded"}))
    assert code == 0
    assert re.findall(r"L-general-(\d+)", text) == ["1", "4", "5"]
    assert "partly, S: four" in text and "five, reworded" in text
