"""Source text: a typed number is a word in the source, and only the source shows it.

A limit, size or count a person is told is read from where the app holds it
(L-general-8601): `core/limits.py` for the Guide (`{limit:}`, `{size:}`) and the
page (`prefs.limits`). This fails on one typed by hand."""

import ast
import re
from pathlib import Path

from tessellate.core import limits, names

ROOT = Path(__file__).resolve().parents[1]
TYPED = re.compile(r"\b\d[\d,.]*\s?(?:KB|MB|GB)\b|\b\d[\d,]*\s(?:characters|letters)\b|\bunused for \d+|\b(?:at least|over) \d[\d,]*\s?(?:MB|characters|days)")

#: Numbers that are a fact about something outside the app, or an instruction to a
#: model, not a limit the app holds. Add a line only with that reason.
FACTS = {
    "4 GB or fewer",  # the low-power rule, stated as a machine
    "2 cores or 4 GB",
    "4 GB of memory",
    "under 90 characters",  # how long a model is asked to write, not a limit on the person
}


def _guide_strings():
    for path in sorted((ROOT / "src/tessellate/ai").glob("help_topics*.py")) + [ROOT / "src/tessellate/ai/guide_advice.py"]:
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                yield path.name, node.value


def _page_strings():
    quoted = re.compile(r'"((?:[^"\\\n]|\\.)*)"|`((?:[^`\\\n]|\\.)*)`')
    for path in sorted((ROOT / "frontend/js").glob("*.js")):
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.lstrip().startswith(("//", "*", "/*")):
                continue
            for match in quoted.finditer(line):
                yield path.name, match[1] or match[2] or ""
    for path in [ROOT / "frontend/index.html", *sorted((ROOT / "frontend/surfaces").glob("*.html"))]:
        yield path.name, re.sub(r"<!--.*?-->", "", path.read_text(encoding="utf-8"), flags=re.S)


def test_no_limit_is_typed_by_hand():
    found = [
        f"{name}: …{text[max(0, m.start() - 40):m.end() + 10]}…"
        for name, text in [*_guide_strings(), *_page_strings()]
        for m in TYPED.finditer(text)
        if not any(fact in text[max(0, m.start() - 20):m.end() + 20] for fact in FACTS)
    ]
    assert not found, "Read it from core/limits.py:\n" + "\n".join(found)


def test_every_guide_placeholder_has_a_value():
    for name, text in _guide_strings():
        assert "{limit:" not in limits.fill(text) and "{size:" not in limits.fill(text), name


def test_the_page_is_told_the_limits(client):
    told = client.get("/auth/status").json()["limits"]
    assert told == limits.values()
    used = set()
    for name, text in _page_strings():
        used |= set(re.findall(r"data-limit-(?:text|placeholder)=\"[^\"]*?\{([a-z_]+)\}", text))
    used |= {m for p in (ROOT / "frontend/js").glob("*.js") for m in re.findall(r"prefs\.limits\.([a-z_]+)", p.read_text(encoding="utf-8"))}
    assert used and used <= set(told), used - set(told)


def test_the_bench_refusal_names_the_switch_the_page_has():
    """Source text: the sentence points at a place in the markup (L-general-8605)."""
    from pathlib import Path

    from tessellate.api import routes_bench

    page = (Path(__file__).resolve().parents[1] / "frontend" / "surfaces" / "settings.html").read_text(encoding="utf-8")
    said = names.fill(routes_bench.OFF)
    assert "Test my models" in said and "What it knows" not in said
    assert 'data-say="{name:testModels}"></h3>' in page and 'id="pref-model-bench"' in page


def test_atlas_without_a_model_says_neither_please_nor_plain_rule():
    """Source text: the app never says Please, and "by plain rule" means nothing to a newcomer (L-chat-8601). A letter, an
    invitation or a toast it writes is said to someone else, in the person's own name."""
    from pathlib import Path

    said = re.compile(r"""["'“][^"'\n]*(?:\bPlease [a-z]|by plain rule)""")
    ai = Path(__file__).resolve().parents[1] / "src" / "tessellate" / "ai"
    found = [
        f"{path.name}: {line.strip()[:120]}"
        for path in sorted(ai.glob("composer*.py"))
        if path.name not in ("composer_draft_letters.py", "composer_occasion.py", "composer_pieces.py")
        for line in path.read_text(encoding="utf-8").splitlines()
        if said.search(line) and not line.lstrip().startswith(("#", '"""'))
    ]
    assert not found, "\n".join(found[:20])


#: Formats rather than limits: what a key or a hash is made of.
FORMATS = ("The SHA-256 is 64 characters", "A recovery key is 32 letters", "not a Hugging Face token")


def test_no_refusal_types_its_limit():
    """Source text: the message a person is shown when the server refuses."""
    found = []
    for path in sorted((ROOT / "src/tessellate").rglob("*.py")):
        for call in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if not (isinstance(call, ast.Call) and getattr(call.func, "id", getattr(call.func, "attr", "")) in ("HTTPException", "ToolError", "EngineError", "ValueError")):
                continue
            for node in ast.walk(call):
                if isinstance(node, ast.Constant) and isinstance(node.value, str) and TYPED.search(node.value) and not any(f in node.value for f in FORMATS):
                    found.append(f"{path.name}:{node.lineno}: {node.value[:80]}")
    assert not found, "\n".join(found)


def test_a_part_built_later_has_its_limits_filled_as_it_arrives():
    """The new-password box in Settings, Account had an empty hint: its pane is built after the one fill."""
    build = (ROOT / "frontend/js/settings-body.js").read_text(encoding="utf-8")
    build = build[build.index("function surfaceBuild(") :]
    assert "prefs.limitWords(host)" in build[: build.index("\n}\n")]
