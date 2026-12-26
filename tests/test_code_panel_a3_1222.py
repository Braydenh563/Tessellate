"""Source text: CSS rules and wiring in classic scripts, whose look and clicks need a browser.

Audit a3 1222, what w-codepanel-1222 left of the run panel's lows."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

node = pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")

ROOT = Path(__file__).resolve().parent.parent
CSS = (ROOT / "frontend" / "css" / "library-lazy.css").read_text(encoding="utf-8")


def test_an_error_row_has_no_tint_under_its_line_link():
    """The muted link over the error tint measured 4.46:1 in the light theme; the tint is gone, the icon says the kind."""
    rules = _js("documents-cm-theme-rules.js")
    for kind in ("is-error", "is-warn", "is-err"):
        for rule in re.findall(rf'"[^"]*cm-run-row\.{kind}[^"]*": \{{([^}}]*)\}}', rules):
            assert "background" not in rule, (kind, rule)


def test_a_phone_status_has_a_line_of_its_own_rather_than_being_cut():
    """"Stopped by an error." showed as "Stopped..." (73px of 129 at 390, 43px at 360: L-general-3254)
    beside six 44px buttons. The tabs and Close now fill the first row, so its line is the one under them."""
    phone = CSS[CSS.index("/* The panel on a phone") :][:1800]
    assert "flex: 1 0 calc(100% - var(--target-min))" in phone
    rule = re.search(r"  \.cm-run-panel > \.cm-run-head > \.cm-run-status \{([^}]*)\}", phone)
    assert rule and "flex: 1 1 0" in rule.group(1) and "line-clamp" not in rule.group(1)


def _js(name: str) -> str:
    return (ROOT / "frontend" / "js" / name).read_text(encoding="utf-8")


def _fn(source: str, name: str) -> str:
    """A function's text: to the next brace at its own indent."""
    start = source.index(f"function {name}(")
    indent = source[source.rindex("\n", 0, start) + 1 : start]
    return source[start : source.index(f"\n{indent}}}\n", start) + len(indent) + 3]


def _node(script: str) -> str:
    done = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True)
    return done.stdout


@node
def test_a_json_trailing_comma_is_marked_on_the_comma():
    """It was marked on the closing brace's line, so its quick fix was not
    offered where the comma is (audit a3)."""
    source = _js("documents-code-check.js")
    script = _fn(source, "docJsonErrorAt") + (
        "process.stdout.write(JSON.stringify([docJsonErrorAt('{\"a\": 1,\\n}'), docJsonErrorAt('[1, 2,\\n\\n]')]))"
    )
    assert [e["at"] for e in json.loads(_node(script))] == [7, 5]


@node
def test_python_completion_offers_a_submodule_after_the_dot():
    """`os.pa` listed nothing: the table holds `os.path` as a module of its
    own, not as a name in `os` (audit a3)."""
    script = _fn(_js("documents-code-check.js"), "docPyStdlibRows") + (
        "const m = {os: [['sep','constant','','']], 'os.path': [], 'os.path.x': []};"
        "process.stdout.write(JSON.stringify(docPyStdlibRows(m, new Map([['os','os']]), 'os')))"
    )
    assert [row[:2] for row in json.loads(_node(script))] == [["sep", "constant"], ["path", "namespace"]]


@node
def test_a_misspelt_css_property_is_a_problem():
    """`paddding: 4px` parses, so nothing was said of it (audit a3). Custom and
    vendor names, and an at-rule's descriptors, are not judged."""
    script = _fn(_js("documents-code-lint.js"), "cssNames") + (
        "const CSS = {supports: (n) => n === 'padding'};"
        "const text = 'paddding padding -webkit-x src colour';"
        "const at = (name) => ({name: 'PropertyName', from: text.indexOf(name), to: text.indexOf(name) + name.length});"
        "const nodes = [at('paddding'), at('padding '.trim()), at('-webkit-x'), {name: 'AtRule', skip: at('src')}, at('colour')];"
        "const tree = {iterate: ({enter}) => nodes.forEach((n) => { if (enter(n) !== false && n.skip) enter(n.skip); })};"
        "const CM = {language: {syntaxTree: () => tree}};"
        "const state = {doc: {sliceString: (a, b) => text.slice(a, b)}};"
        "process.stdout.write(JSON.stringify(cssNames(CM, state)))"
    )
    found = json.loads(_node(script))
    assert [d["message"].split("”")[0].lstrip("“") for d in found] == ["paddding", "colour"]
    assert {d["severity"] for d in found} == {"warning"}
    #: Only a .css file is asked (SCSS and Less have their own words).
    assert 'ext === "css" && (await lazyScript("/js/documents-code-lint.js"))' in _js("documents-code-check.js")


def test_the_assistant_says_needs_a_model_once():
    """With no model the panel's notice and the answer under it said the same
    sentence (audit a3). The buttons themselves do open the model offer."""
    source = _js("documents-codekit.js")
    line = r'docAssistSay\(\$\("doc-assist-model-line"\)\.classList\.contains\("hidden"\) \? body\.text : "That question needs a model\."\);'
    #: Said, then the app's own steps if the question was about the app, then nothing else: the text is not drawn below too.
    offer = r"if \(body\.app\) docAssistOfferApp\(area, body\.app\);"
    assert re.search(r'if \(body\.kind === "needs_model"\) \{\s*' + line + r"\s*" + offer + r"\s*return;\s*\}", source)
