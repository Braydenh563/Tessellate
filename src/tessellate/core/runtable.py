"""What Run does with each kind of file: the one table (L-general-4516).

The Run button, its menu and messages (served on `GET /documents/file-types`),
the Guide (`help_topics_more_mid`) and Settings, Packages read this. Adding a
language is a row here and, where it runs, a row in `frontend/js/run-core.js`
(`tests/test_run_table_6900.py` keeps the two agreeing).

**A run stays in the browser's sandbox** (`api/run_sandbox.py`): no network,
none of the app's storage or token, no files. A compiler or interpreter on the
computer would have all of those, so none is started; a type that needs one
says so (LEDGER L-documents-6900 is the owner's call).
"""

from __future__ import annotations

from dataclasses import dataclass

from tessellate.core.listing import listed


@dataclass(frozen=True)
class RunWay:
    label: str
    #: The sandbox page it runs in, "main" or "python"; "" does not run.
    page: str = ""
    #: What must be on the computer; "" for nothing.
    needs: str = ""
    #: How its tests run and how it is debugged; "" is not available.
    tests: str = ""
    debug: str = ""
    #: Shown rather than run: the button's title ("Preview this drawing").
    preview: str = ""
    #: What `input()` or `prompt()` reads from the panel's Input box.
    reads: str = ""
    #: A fenced block of this language in Markdown has its own Run.
    block: bool = True


def _script(label: str) -> RunWay:
    return RunWay(label, "main", tests="describe, it and expect, built in", debug="the built-in stepper", reads="prompt()")


TABLE: dict[str, RunWay] = {
    "js": _script("JavaScript"),
    "ts": _script("TypeScript"),
    "html": RunWay("HTML", "main"),
    "css": RunWay("CSS", "main", preview="Preview this stylesheet on a sample page"),
    "svg": RunWay("SVG", "main", preview="Preview this drawing"),
    "csv": RunWay("CSV", "main", preview="Preview this file as a table", block=False),
    "sql": RunWay("SQL", "main"),
    "py": RunWay("Python", "python", needs="the Python package", tests="unittest and test_ functions", debug="Python's bdb", reads="input()"),
    "bash": RunWay("Bash", needs="a Bash shell"),
    "c": RunWay("C", needs="a C compiler"),
    "cpp": RunWay("C++", needs="a C++ compiler"),
    "cs": RunWay("C#", needs=".NET"),
    "dockerfile": RunWay("Dockerfile", needs="Docker"),
    "go": RunWay("Go", needs="Go"),
    "java": RunWay("Java", needs="a Java kit (JDK)"),
    "kt": RunWay("Kotlin", needs="the Kotlin compiler"),
    "lua": RunWay("Lua", needs="Lua"),
    "makefile": RunWay("Makefile", needs="make"),
    "php": RunWay("PHP", needs="PHP"),
    "pl": RunWay("Perl", needs="Perl"),
    "ps1": RunWay("PowerShell", needs="PowerShell"),
    "r": RunWay("R", needs="R"),
    "rb": RunWay("Ruby", needs="Ruby"),
    "rs": RunWay("Rust", needs="the Rust compiler"),
    "sass": RunWay("Sass", needs="a Sass compiler"),
    "scala": RunWay("Scala", needs="Scala"),
    "styl": RunWay("Stylus", needs="a Stylus compiler"),
    "swift": RunWay("Swift", needs="Swift"),
    "vb": RunWay("Visual Basic", needs=".NET"),
    "vbs": RunWay("VBScript", needs="Windows Script Host"),
    "vue": RunWay("Vue", needs="a Vue build step"),
}

#: Code types with nothing to run: a patch, settings and two schemas. No Run.
NOT_PROGRAMS = ("diff", "env", "graphql", "proto")


def with_tests() -> list[str]:
    return [ext for ext, way in TABLE.items() if way.tests]


def with_debug() -> list[str]:
    return [ext for ext, way in TABLE.items() if way.debug]


def debugged(word: str = "and") -> str:
    """The languages Debug steps, said as a list: the Guide's words."""
    return _names(with_debug(), word)


def _names(exts: list[str], word: str = "and") -> str:
    """"JavaScript, TypeScript and Python", from the rows' labels."""
    return listed([TABLE[ext].label for ext in exts], word)


def _cannot(way: RunWay, have: str, what: str, others: list[str]) -> str:
    if have:
        return ""
    if not way.page:
        return f"{way.label} does not run here, so it has no {what}."
    return f"{what.capitalize()} {'are' if what.endswith('s') else 'is'} for {_names(others)}, not {way.label}."


def row(ext: str) -> dict | None:
    """One type's row as the page takes it, with the sentences it shows."""
    way = TABLE.get(ext)
    if way is None:
        return None
    why = "" if way.page else f"{way.label} does not run here: it needs {way.needs}, and Run never starts programs on your computer."
    return {
        "page": way.page,
        "needs": way.needs,
        "tests": way.tests,
        "debug": way.debug,
        "preview": way.preview,
        "reads": way.reads,
        "block": way.block,
        "why": why,
        "no_tests": _cannot(way, way.tests, "tests", with_tests()),
        "no_debug": _cannot(way, way.debug, "debugger", with_debug()),
    }


def summary() -> list[str]:
    """What runs with nothing added, what needs a package and what does not run: the Guide's and Settings' lines."""
    free = [ext for ext, way in TABLE.items() if way.page and not way.needs]
    packaged = [ext for ext, way in TABLE.items() if way.page and way.needs]
    full = [ext for ext in with_tests() if ext in free]
    lines = [f"Runs with nothing added: {_names(free)}. Tests and Debug: {_names(full)}."]
    lines += [f"Runs, with tests and Debug, once {TABLE[ext].needs} is installed: {TABLE[ext].label}." for ext in packaged]
    lines.append(f"Other code, such as {_names(['c', 'go', 'rs'])}, does not run here: it needs a program on your computer.")
    return lines
