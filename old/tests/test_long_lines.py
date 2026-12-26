"""The rule on new code's line length (scripts/long_lines.py, L-general-3707), run on a repository of its own."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from scripts import long_lines

LONG = "const a = " + " + ".join(f"value{n}" for n in range(24)) + ";"


@pytest.fixture
def repo(tmp_path, monkeypatch) -> Path:
    def git(*args):
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false", *args], cwd=tmp_path, check=True, capture_output=True)

    (tmp_path / "frontend/js").mkdir(parents=True)
    (tmp_path / "frontend/js/a.js").write_text(LONG + "\n", encoding="utf-8")
    git("init", "-q")
    git("add", "-A")
    git("commit", "-qm", "one")
    monkeypatch.setattr(long_lines, "ROOT", tmp_path)
    return tmp_path


def _write(repo: Path, name: str, text: str) -> None:
    (repo / "frontend/js" / name).write_text(text, encoding="utf-8")
    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)


def test_an_added_long_line_is_refused_and_named(repo, capsys):
    assert len(LONG) > long_lines.LIMIT
    _write(repo, "a.js", LONG + "\nlet b;\n" + LONG.replace("a =", "c =") + "\n")
    assert long_lines.main(["--staged"]) == 1 and long_lines.main(["HEAD"]) == 1
    assert "frontend/js/a.js:3: " in capsys.readouterr().out


def test_old_lines_and_lines_moved_to_another_file_pass(repo):
    _write(repo, "a.js", "let b;\n")
    _write(repo, "b.js", "  " + LONG + "\n")
    assert long_lines.main(["--staged"]) == 0


def test_a_base_that_is_not_there_is_an_error_not_a_pass(repo):
    assert long_lines.main(["no-such-ref"]) == 2


@pytest.mark.parametrize("line", ['say("' + "word " * 60 + '");', "// see https://example.org/" + "a" * 200, "x = '" + "a\\'" * 90 + "'"])
def test_what_cannot_be_broken_is_not_counted(line):
    assert len(line) > long_lines.LIMIT >= long_lines.length(line)


def test_code_inside_a_template_counts():
    assert long_lines.length("`${" + "value + " * 30 + "value}`") > long_lines.LIMIT
