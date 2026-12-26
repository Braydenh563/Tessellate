"""Source text: a second copy of a name and a token no script fills are faults of the files, not of one page.

One table with the plain and the technical name of a thing (L-general-8600), read by everything that says one.

frontend/js/names.js holds it; core/names.py reads the same file for the server's words. These walk the table: each
name shown in both states and found by both, and typed nowhere else.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from tessellate.ai import help_chat
from tessellate.core import extras, jobruns, names

from tests._app_js import app_js_text

ROOT = Path(__file__).resolve().parents[1]
FRONTEND = ROOT / "frontend"
NAMES_JS = FRONTEND / "js" / "names.js"
TABLE = names.table()
TOKEN = re.compile(r"\{name:(\w+)(?::[^}|]+)?(?:\|low)?\}")

#: Names that are also ordinary words or the name of something else the app has, so finding one says nothing.
EVERYDAY = {
    "Compression", "Search models", "Background model", "Search model", "Search by meaning", "Voice notes", "Desktop window",
    "Import documents", "Move to bin", "Drop", "Rearrange", "Regenerate", "Reads at once", "Board settings", "Background pass",
    "The cursor", "The caret", "The context window", "Context window", "What it can read at once", "Without a model",
    "Read scanned PDFs", "Tool calling without Ollama", "Built-in model runner", "Utility model", "Embedding model",
    "Embedding models", "Semantic search", "Model bench", "Cursor position", "Link it here", "Search index rebuild",
    "Browser-like web reads", "Read text in pictures", "Run Python files", "A second grammar checker", "Translate offline", "Built-in model",
    "Match by meaning", "Speaker labels, engine", "Speech detection, engine", "Model server",
}


def _surfaces() -> dict[Path, str]:
    return {path: path.read_text(encoding="utf-8") for path in sorted((FRONTEND / "surfaces").glob("*.html"))}


def _scripts() -> dict[Path, str]:
    return {path: path.read_text(encoding="utf-8") for path in sorted((FRONTEND / "js").rglob("*.js")) if "vendor" not in path.parts}


def _server() -> dict[Path, str]:
    return {path: path.read_text(encoding="utf-8") for path in sorted((ROOT / "src" / "tessellate").rglob("*.py"))}


def _shown(path: Path, text: str) -> str:
    """The text a person can meet: no comment, no docstring, no list of words to search by."""
    if path.suffix == ".html":
        text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
        return re.sub(r'data-synonyms="[^"]*"', "", text)
    if path.suffix == ".js":
        text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
        text = re.sub(r"(?m)(^|\s)//.*$", "", text)
        return re.sub(r'\b(?:keywords|words|also):\s*"[^"]*"', "", text)
    text = re.sub(r'"""(?:.|\n)*?"""', '""', text)
    text = re.sub(r'"keywords": \((?:.*?\n\s*\),|[^\n]*\),?)', "", text, flags=re.S)
    return re.sub(r"(?m)(^|\s)#.*$", "", text)


def test_the_table_holds_two_names_for_each_thing():
    assert len(TABLE) >= 35
    for key, pair in TABLE.items():
        assert len(pair) == 2 and all(pair) and pair[0] != pair[1], key
        for name in pair:
            assert name == name.strip() and name.lstrip("% ")[0].isupper() == (name[0] != "%") and "\u2014" not in name and "!" not in name, (key, name)


def test_every_name_is_used_and_every_use_is_in_the_table():
    used: set[str] = set()
    for text in [*_surfaces().values(), *_scripts().values(), *_server().values(), (FRONTEND / "index.html").read_text(encoding="utf-8")]:
        used |= set(TOKEN.findall(text))
        used |= set(re.findall(r'\bappName(?:\.low|\.other)?\("(\w+)"\)', text)) | set(re.findall(r'\bnames\.say\("(\w+)"\)', text))
        for held in re.findall(r'data-names="([^"]*)"', text):
            used |= set(held.split())
    used -= {"key", "path"}  # the comment that says how a token is written, and a route's own `{name:path}`
    assert used == set(TABLE)


def test_no_name_is_typed_a_second_time():
    typed = []
    wanted = {name for pair in TABLE.values() for name in pair if name not in EVERYDAY}
    assert len(wanted) >= 35
    #: As it stands on a label, and as it stands in a sentence; one word on its own in small letters is a field's name.
    wanted |= {name[0].lower() + name[1:] for name in wanted if " " in name}
    look = re.compile(r"(?<!\w)(?:" + "|".join(sorted(map(re.escape, wanted), key=len, reverse=True)) + r")(?!\w)")
    for path, text in {**_surfaces(), **_scripts(), **_server()}.items():
        if path == NAMES_JS or path.name.startswith("help_title_keywords"):
            continue
        for found in look.finditer(_shown(path, text)):
            around = _shown(path, text)[max(0, found.start() - 40): found.end() + 20]
            typed.append(f"{path.relative_to(ROOT)}: {around!r}")
    assert not typed, "\n".join(typed)


def _node(script: str) -> object:
    if not shutil.which("node"):
        pytest.skip("node is not installed")
    dom = "const store = {}; globalThis.window = globalThis; globalThis.prefs = { get: (k) => store[k] ?? 'off' };\n"
    out = subprocess.run(["node", "-e", dom + NAMES_JS.read_text(encoding="utf-8") + script], capture_output=True, text=True, check=True, timeout=30)
    return json.loads(out.stdout)


def test_the_page_and_the_server_say_the_same_in_both_states():
    said = _node("""
      const all = () => Object.keys(appName.TABLE).map((key) => [key, appName(key), appName.low(key), appName.other(key), appName.fill(`{name:${key}|low}.`)]);
      const plain = all(); store["technical-names"] = "on";
      globalThis.SURFACES = { unplaced: () => [] }; globalThis.CustomEvent = class {}; globalThis.document = { querySelectorAll: () => [], dispatchEvent() {} };
      appName.refresh(); console.log(JSON.stringify({ plain, technical: all() }));
    """)
    for state in ("plain", "technical"):
        with names.scope(state == "technical"):
            for key, name, low, other, filled in said[state]:
                assert name == names.say(key) == TABLE[key][state == "technical"]
                assert other == TABLE[key][state != "technical"]
                assert low == names.fill(f"{{name:{key}|low}}") and filled == f"{low}."


def test_a_name_made_for_one_of_many_and_a_word_that_is_no_name():
    """A spelling list per language is one row of the table; a note a person called `{name:x}` keeps its own words."""
    text = "{name:pkgSpelling:Dutch}, {name:x}, {name:toString}, {name:searchModels|low}"
    said = _node(f"const t = {json.dumps(text)}; console.log(JSON.stringify([appName.fill(t), appName.both(t)]));")
    assert said[0] == names.fill(text) == "Dutch spelling, {name:x}, {name:toString}, search models"
    assert said[1].split(" ") == " ".join(names.both(text)).split(" ")
    with names.scope(True):
        assert names.fill("{name:pkgSpelling:Dutch}") == "Dutch spelling (Hunspell)"


def test_the_article_before_a_name_fits_both_names():
    """"Choose a {name:searchModel|low}" is "a embedding model" with the switch on."""
    wrong = []
    for path, text in {**_surfaces(), **_scripts(), **_server()}.items():
        for article, key in re.findall(r"\b([Aa]n?) \{name:(\w+)", text):
            wrong += [f"{path.name}: {article} {name}" for name in TABLE[key] if (name[0] in "AEIOaeio") != (len(article) == 2)]
    assert not wrong


def test_every_package_goes_by_a_plain_name():
    """A library in brackets on one row and none on the next was the list half done; its row's facts line names it."""
    for extra in extras.EXTRAS:
        assert vars(extra)["label"].startswith("{name:pkg") and "(" not in extra.label, extra.id
        with names.scope(True):
            assert extra.label.endswith(")"), extra.id


def test_no_package_is_called_by_its_library_in_words_of_its_own():
    """"the Needle package" and "the local model package" named rows that are on the screen under other names."""
    made_up = re.compile(r"Needle (?:package|extra)|local model package")
    said = [f"{path.name}: {found}" for path, text in {**_surfaces(), **_scripts(), **_server()}.items() for found in made_up.findall(_shown(path, text))]
    assert not said, said


def test_the_page_itself_holds_no_name_to_fill():
    """index.html is drawn before any script has run, so a name in it would flash the wrong one at a start."""
    raw = (FRONTEND / "index.html").read_bytes().decode("utf-8")  # as it is sent: `read_text` puts the surfaces back in (conftest)
    assert "data-say" not in raw and "{name:" not in raw


@pytest.mark.parametrize("header", ["", "technical"])
def test_the_guide_lists_and_finds_each_thing_by_either_name(client, header):
    asked = {"X-Names": header} if header else {}
    page = client.get("/help/topics", headers=asked).json()
    text = json.dumps(page, ensure_ascii=False)
    assert "{name:" not in text
    titles = {t["id"]: t["title"] for g in page["groups"] for t in g["topics"]}
    assert titles["model-bench"] == TABLE["testModels"][bool(header)]
    for pair in names.examples().values():
        for name in pair:
            found = client.get("/help/topics", params={"q": name}, headers=asked).json()["groups"]
            assert {"technical-names", "technical-names-more", "technical-names-packages"} & {t["id"] for g in found for t in g["topics"]}, name


def test_the_guide_answers_a_question_about_either_name():
    for pair in names.examples().values():
        for name in pair:
            assert help_chat.topics_for(f"what is {name}"), name


def test_what_the_server_lists_follows_the_request():
    package = extras.EXTRAS_BY_ID["semantic"]
    assert package.label == TABLE["pkgMeaning"][0]
    assert jobruns.kind_label("autonomous") == TABLE["tidyRun"][0]
    with names.scope(True):
        assert package.label == TABLE["pkgMeaning"][1]
        assert jobruns.kind_label("autonomous") == TABLE["tidyRun"][1]
        #: A run with no title of its own was kept under the plain name, and is still that kind's run.
        assert jobruns.shown_title("autonomous", TABLE["tidyRun"][0]) == TABLE["tidyRun"][1]
        assert jobruns.shown_title("autonomous", "Tidying 4 notes") == "Tidying 4 notes"
        #: What is stored for later is the plain name, whoever asked for it.
        assert names.plain("{name:tidyRun}") == TABLE["tidyRun"][0]


def test_what_is_already_on_the_screen_follows_the_switch():
    """Packages and Activity are drawn from a reply: each is read again, and a package's row holds its token (measured
    in the browser: the open pane said "Voice notes" until it was left and opened again)."""
    row = extras._status_row(extras.EXTRAS_BY_ID["semantic"])
    assert row["says"] == "{name:pkgMeaning}" and row["label"] == TABLE["pkgMeaning"][0]
    for name in ("settings-packages.js", "activity-panel.js", "settings-find.js"):
        assert 'addEventListener("names-changed"' in (FRONTEND / "js" / name).read_text(encoding="utf-8"), name


def test_the_switch_is_a_setting_like_the_others():
    code = app_js_text()
    assert '"technical-names": { default: "off"' in code  # in the preferences schema: exported, imported and reset with the rest
    #: Every window's own way to ask: the app's, the companion's, the quick capture's and the web clipper's.
    for name in ("prefs.js", "desk-companion.js", "capture-env.js", "clip.js"):
        assert re.search(r'"X-Names"|\.\.\.namesHeader\(\)', (FRONTEND / "js" / name).read_text(encoding="utf-8")), name
    row = re.search(r'<label class="setting-check"[^>]*>\s*<input type="checkbox" id="technical-names-toggle">', surface := _surfaces()[FRONTEND / "surfaces" / "settings.html"])
    assert row and surface.index('id="settings-appearance"') < row.start()


#: The same thing in other words, said by the card's own `readsAtOnce`.
SAID_BY_ANOTHER = {"readRoom", "readsAtOnceShort"}
#: A package's library is in the facts line of its own row and in the Guide, open to key and touch: a card with 26 of them is a wall.
ON_ITS_ROW = {key for key in TABLE if key.startswith("pkg")}


def test_every_name_is_in_a_help_card():
    """A tooltip needs a pointer; the '?' of the place a name shows in opens by key and by touch, and says its other name."""
    pages = "".join([*_surfaces().values(), (FRONTEND / "index.html").read_text(encoding="utf-8")])
    said = {key for found in re.findall(r'data-names="([^"]*)"', pages) for key in found.split()}
    assert set(TABLE) - said - SAID_BY_ANOTHER - ON_ITS_ROW == set()
    assert said <= set(TABLE)


def test_a_reply_never_holds_a_raw_token():
    """The text of a reply is saved, copied, exported and read by the model; only its button carries the token."""
    from tessellate.ai import composer_web

    for can in (True, False):
        for said in (composer_web.start_reply(can_start=can), composer_web.search_down("it did not answer", "", "searxng", can_start=can)):
            assert "{name:" not in said["text"]
            lines = said["text"].split("\n\n")
            for one in [said["offer"], *said["offer"]["also"]]:
                assert not one["label"] or one.get("line", one["label"]) in lines


def test_the_messages_that_name_a_setting_name_the_one_on_the_screen():
    from tessellate.ai import cloud_models
    from tessellate.core import names

    for on in (False, True):
        with names.scope(on):
            assert names.say("keepAtlas") in names.fill(cloud_models._REFUSED.format(model="m"))
