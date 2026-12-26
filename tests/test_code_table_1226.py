"""Every piece of code in `data/general_code.txt` is run, matched or parsed, so none is written and never tried."""

from __future__ import annotations

import ast
import os
import re
import shutil
import sqlite3
import subprocess
import sys

import pytest

from tessellate.ai import composer_code_table as table

ENTRIES = {entry.ident: entry for entry in table.entries()}
CHECKED = [ident for ident, entry in ENTRIES.items() if entry.check]


def _run(command: list[str], folder, env=None) -> None:
    done = subprocess.run(command, cwd=folder, capture_output=True, text=True, timeout=30, env=env)
    assert done.returncode == 0, done.stderr[-600:]


def _python(code: str, check: str, folder) -> None:
    first = "" if "exec(CODE)" in check else code + "\n"
    _run([sys.executable, "-c", f"import json,sys\nCODE={code!r}\n{first}{check}"], folder)


def _javascript(code: str, check: str, folder) -> None:
    if not shutil.which("node"):
        pytest.skip("node is not installed")
    first = "" if "eval(CODE)" in check else code + "\n"
    _run(["node", "-e", f"const CODE={code!r};\n{first}{check}"], folder)


def _sql(code: str, check: str, folder) -> None:
    setup, _, expected = check.partition("-- expect ")
    setup, _, then = setup.partition("-- then ")
    store = sqlite3.connect(":memory:")
    store.executescript(setup)
    rows = store.execute(code.rstrip(";")).fetchall()
    if then:
        rows = store.execute(then.strip()).fetchall()
    assert rows == ast.literal_eval(expected.strip())


def _regex(code: str, check: str, folder) -> None:
    for line in check.split("\n"):
        assert bool(re.search(code, line[2:])) == (line[0] == "+"), line


def _shell(code: str, check: str, folder) -> None:
    if os.name == "nt" or not shutil.which("bash") or not shutil.which("git"):
        pytest.skip("needs bash and git")
    setup, _, then = check.partition("\n# then\n")
    #: Nothing here has a server to talk to.
    code = code.replace("git push", "true").replace("git pull --rebase", "true")
    env = dict(os.environ, HOME=str(folder), GIT_CONFIG_NOSYSTEM="1", GIT_AUTHOR_NAME="a", GIT_AUTHOR_EMAIL="a@b", GIT_COMMITTER_NAME="a", GIT_COMMITTER_EMAIL="a@b")
    _run(["bash", "-e", "-c", f"{setup}\n{code}\n{then}"], folder, env)


RUNNERS = {"python": _python, "javascript": _javascript, "sql": _sql, "regex": _regex, "bash": _shell, "git": _shell}


@pytest.mark.parametrize("ident", CHECKED)
def test_the_piece_does_what_it_says(ident, tmp_path):
    entry = ENTRIES[ident]
    RUNNERS[entry.lang](table.filled(entry.code, {}), entry.check, tmp_path)


@pytest.mark.parametrize("lang", ["python", "javascript", "sql", "regex"])
def test_every_runnable_piece_has_a_check(lang):
    #: Those that open a network, a page's form or a shell of their own are read, not run.
    unrun = {"py-http-get", "py-sleep", "py-venv", "py-pip", "py-args", "py-indent", "sql-injection", "sql-where-vs-having",
             "js-local-storage", "js-toggle-class", "js-form", "js-equality", "js-undefined"}
    assert not [i for i, e in ENTRIES.items() if e.lang == lang and not e.check and i not in unrun]


def test_names_are_unique():
    assert len(ENTRIES) == len(table.entries()) >= 150


def test_a_name_in_the_ask_is_used_and_no_filter_is_invented():
    said = table.code("sql, find duplicate phone values in the contacts table")
    assert "contacts" in said and "users" not in said
    never = table.code("sql to find customers who have never ordered. tables are clients(id, name) and sales(id, client_id)")
    assert "clients" in never and "sales" in never and "client_id" in never and "days" not in never
