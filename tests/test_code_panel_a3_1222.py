"""Audit a3 1222, what w-codepanel-1222 left of the run panel's lows."""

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


def test_an_error_rows_line_link_takes_the_rows_text_colour():
    """The muted link over the error tint measured 4.46:1 in the light theme."""
    assert re.search(r"\.cm-run-row\.is-error \.cm-run-line \{\s*color: inherit;", CSS)


def test_a_phone_status_wraps_in_its_row_rather_than_being_cut():
    """"Stopped by an error." showed as "Stopped..." (73px of 129 at 390), six
    44px buttons taking the rest of the row."""
    rule = re.search(r"\.cm-run-panel > \.cm-run-head \.cm-run-status:not\(:empty\) \{([^}]*)\}", CSS)
    assert rule and "white-space: normal" in rule.group(1) and "-webkit-line-clamp: 2" in rule.group(1)


def _js(name: str) -> str:
    return (ROOT / "frontend" / "js" / name).read_text(encoding="utf-8")


def _fn(source: str, name: str) -> str:
    """A top-level function's text: to the next brace at the margin."""
    start = source.index(f"function {name}(")
    return source[start : source.index("\n}\n", start) + 3]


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
    script = _fn(_js("documents-code-check.js"), "docCssUnknown") + (
        "const CSS = {supports: (n) => n === 'padding'};"
        "const text = 'paddding padding -webkit-x src colour';"
        "const at = (name) => ({name: 'PropertyName', from: text.indexOf(name), to: text.indexOf(name) + name.length});"
        "const nodes = [at('paddding'), at('padding '.trim()), at('-webkit-x'), {name: 'AtRule', skip: at('src')}, at('colour')];"
        "const tree = {iterate: ({enter}) => nodes.forEach((n) => { if (enter(n) !== false && n.skip) enter(n.skip); })};"
        "const CM = {language: {syntaxTree: () => tree}};"
        "const state = {doc: {sliceString: (a, b) => text.slice(a, b)}};"
        "process.stdout.write(JSON.stringify([docCssUnknown(CM, state, 'css'), docCssUnknown(CM, state, 'scss')]))"
    )
    found, other = json.loads(_node(script))
    assert [d["message"].split("”")[0].lstrip("“") for d in found] == ["paddding", "colour"]
    assert {d["severity"] for d in found} == {"warning"} and other == []
