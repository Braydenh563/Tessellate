"""Source text: which file holds a list cannot be asserted by behaviour, so the no-second-list and run-core checks read it.

One table says what each file type does under Run (L-general-4516, L-documents-3257).

`core/runtable.py` is the source the Run button and its menu, the Guide and
Settings, Packages read. A run stays in the browser's sandbox: no route starts
a program on the computer for a document.
"""

from __future__ import annotations

import re
from pathlib import Path

from tessellate.ai.help_chat import HELP_TOPICS
from tessellate.core import filetypes, runtable

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"


def _languages() -> dict[str, str]:
    """run-core.js's `RUN_LANGS`, each row's own text."""
    source = (JS / "run-core.js").read_text(encoding="utf-8")
    body = source[source.index("const RUN_LANGS = {") :]
    body = body[: body.index("\n  };")]
    parts = re.split(r"^    (\w+): \{", body, flags=re.M)[1:]
    return dict(zip(parts[::2], parts[1::2], strict=True))


def test_the_table_and_the_run_protocol_agree():
    languages = _languages()
    assert {ext for ext, way in runtable.TABLE.items() if way.page} == set(languages)
    for ext, row in languages.items():
        way = runtable.TABLE[ext]
        assert bool(way.tests) == bool(re.search(r"^      test:", row, re.M)), ext
        assert bool(way.debug) == bool(re.search(r"^      debug:", row, re.M)), ext
        assert way.page == ("python" if 'page: "python"' in row else "main"), ext


def test_every_code_type_is_in_the_table_or_is_not_a_program():
    code = {ft.ext for ft in filetypes.FILE_TYPES if ft.group == "Code"}
    assert code - set(runtable.TABLE) == set(runtable.NOT_PROGRAMS)


def test_a_type_that_does_not_run_says_what_it_needs_in_one_line():
    stuck = {ext: way for ext, way in runtable.TABLE.items() if not way.page}
    assert {"bash", "c", "cpp", "go", "java", "rs", "rb"} <= set(stuck)
    for ext, way in stuck.items():
        why = runtable.row(ext)["why"]
        assert way.needs and way.needs in why and "\n" not in why and len(why) < 120, ext


def test_a_run_type_without_tests_or_debug_says_why():
    for ext, way in runtable.TABLE.items():
        served = runtable.row(ext)
        assert bool(way.tests) != bool(served["no_tests"]), ext
        assert bool(way.debug) != bool(served["no_debug"]), ext


def test_the_file_types_answer_carries_the_table(client):
    body = client.get("/documents/file-types").json()
    served = {t["ext"]: t["run"] for t in body["types"]}
    assert served["py"]["page"] == "python" and served["py"]["needs"] == "the Python package"
    assert served["js"]["page"] == "main" and served["js"]["needs"] == ""
    assert served["go"]["page"] == "" and served["md"] is None
    assert body["run_summary"] == runtable.summary()


def test_the_guide_reads_the_table():
    topics = {t["id"]: t for t in HELP_TOPICS}
    for line in runtable.summary():
        assert line in topics["code-run"]["body"], line


def test_the_page_keeps_no_second_list():
    for path in sorted(JS.glob("documents*.js")) + [JS / "read-acts.js"]:
        source = path.read_text(encoding="utf-8")
        assert not re.search(r"DOC_RUN_KINDS|DOC_RUN_TESTS|DOC_DEBUG_KINDS", source), path.name
    assert "const RUNS" not in (JS / "read-acts.js").read_text(encoding="utf-8")


def test_settings_packages_shows_the_summary():
    assert "run_summary" in (JS / "settings-packages.js").read_text(encoding="utf-8")


def test_no_route_runs_a_document_on_this_computer(client):
    """The only run routes: the two sandbox pages, what a run may read, and its Activity row."""
    paths = {p for p in client.app.openapi()["paths"] if p.startswith("/documents/run")}
    assert all(p.startswith(("/documents/run-jobs", "/documents/run-data", "/documents/run-sandbox")) for p in paths), paths


def test_what_a_run_reads_and_its_activity_row_stay_behind_the_lock(client):
    """A caller from the network with no token gets neither (private notes: test_run_data_2685.py)."""
    made = client.post("/auth/setup", json={"password": "correct horse battery"})
    assert made.status_code == 200
    client.headers.pop("X-Auth-Token", None)
    client.cookies.clear()
    for method, path in (("get", "/documents/run-data/choices"), ("get", "/documents/run-data/notes?tag=a"), ("post", "/documents/run-jobs")):
        assert getattr(client, method)(path).status_code == 401, path
