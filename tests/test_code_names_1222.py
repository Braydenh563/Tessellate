"""Source text: the menu, F2 and the lazy load need a browser; what a name takes is run in node.

Rename (F2) and Find uses (Shift+F12) take the name the caret is on, not every word spelled like it.

Found by a blind test, 2026-12-22: F2 on a method renamed a loop's variable of the same name and left the method's
own calls, so the program broke; F2 on a loop variable renamed a constructor's parameter.
"""

from __future__ import annotations

from pathlib import Path

from tests.test_code_vscode import _const, _function, node, run

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"
_FUNCS = ["docWordAt", "docReferencesOf"]


def _body() -> str:
    source = (JS / "documents-code-names.js").read_text(encoding="utf-8")
    return (
        "".join(_const(n) for n in ("DOC_CHECK_MAX_CHARS", "DOC_BRACKET_NOT_CODE"))
        + "\nconst window = {};\n"
        + source
        + """
const caret = (marked) => {
  const at = marked.indexOf("|");
  return [marked.slice(0, at) + marked.slice(at + 1), at];
};
const make = (ext, marked) => {
  const [doc, at] = caret(marked);
  const state = CM.state.EditorState.create({ doc, extensions: [docCmLanguageFor(CM, ext)] });
  CM.language.ensureSyntaxTree(state, state.doc.length, 5000);
  return [state.update({}).state, at];
};
const fns = { rename: (ext, marked, next) => {
  const [state, at] = make(ext, marked);
  const refs = window.docNames.uses(CM, state, ext, at);
  return state.update({ changes: window.docNames.changes(refs, next) }).state.doc.toString();
} };
"""
    )


CASES = [
    # A method: its calls, not the loop's variable of the same name.
    (
        "js",
        "class S {\n  ar|ea() { return 1; }\n}\nconst r = s.map((s) => s.area());\nfor (const [n, area] of r) log(area);",
        "size",
        "class S {\n  size() { return 1; }\n}\nconst r = s.map((s) => s.size());\nfor (const [n, area] of r) log(area);",
    ),
    # A loop's variable: not the constructor's parameter, nor the property.
    (
        "js",
        "class S { constructor(name) { this.name = name; } }\nfor (const [na|me] of r) log(name, s.name);",
        "key",
        "class S { constructor(name) { this.name = name; } }\nfor (const [key] of r) log(key, s.name);",
    ),
    # A parameter shadows the outer name, and the outer one stays.
    ("js", "const a = 1;\nfunction f(a) { return a|; }\nlog(a);", "b", "const a = 1;\nfunction f(b) { return b; }\nlog(a);"),
    ("js", "const a| = 1;\nfunction f(a) { return a; }\nlog(a);", "b", "const b = 1;\nfunction f(a) { return a; }\nlog(b);"),
    # A block's `let` is its own; a `var` is the function's.
    ("js", "let x| = 1;\n{ let x = 2; log(x); }\nlog(x);", "y", "let y = 1;\n{ let x = 2; log(x); }\nlog(y);"),
    ("js", "function f() { { var x| = 2; } log(x); }\nlog(x);", "y", "function f() { { var y = 2; } log(y); }\nlog(x);"),
    # The short forms keep the other half: `{ a }` is a property and a variable.
    ("js", "const a| = 1;\nconst o = { a };\nlog(o.a);", "b", "const b = 1;\nconst o = { a: b };\nlog(o.a);"),
    ("js", "const { a| } = o;\nlog(a, o.a);", "b", "const { a: b } = o;\nlog(b, o.a);"),
    ("js", "const o = { a: 1 };\nlog(o.a|);\nconst { a } = o;", "b", "const o = { b: 1 };\nlog(o.b);\nconst { b: a } = o;"),
    ("js", 'import { a } from "x";\nlog(a|);', "b", 'import { a as b } from "x";\nlog(b);'),
    ("js", "const a| = 1;\nexport { a };", "b", "const b = 1;\nexport { b as a };"),
    ("js", "try { go(); } catch (e|) { log(e); }\nconst e = 1;", "err", "try { go(); } catch (err) { log(err); }\nconst e = 1;"),
    # TypeScript: a type is a name too; a parameter that makes a field takes the field with it.
    ("ts", "interface P| { p: P }\nfunction f(x: P): P { return x; }", "Q", "interface Q { p: Q }\nfunction f(x: Q): Q { return x; }"),
    ("ts", "class A {\n  constructor(private n|: number) {}\n  get() { return this.n; }\n}", "m", "class A {\n  constructor(private m: number) {}\n  get() { return this.m; }\n}"),
    # Python: a parameter with its keyword arguments, a method, a local, a global.
    ("py", "def f(na|me):\n    return name\n\nname = 2\nf(name=name)", "key", "def f(key):\n    return key\n\nname = 2\nf(key=name)"),
    ("py", "class A:\n    def ar|ea(self):\n        return 1\n\narea = A().area()", "size", "class A:\n    def size(self):\n        return 1\n\narea = A().size()"),
    ("py", "n| = 1\ndef f():\n    n = 2\n    return n\ndef g():\n    global n\n    n = 3\nprint(n)", "m", "m = 1\ndef f():\n    n = 2\n    return n\ndef g():\n    global m\n    m = 3\nprint(m)"),
    ("py", "x = 1\ny = {x| for x in range(3) if x}\nprint(x)", "k", "x = 1\ny = {k for k in range(3) if k}\nprint(x)"),
    ("py", "from os import path\nprint(path|)", "p", "from os import path as p\nprint(p)"),
    # A name in a string or a comment is not a use.
    ("js", 'const a| = "a"; // a\nlog(a);', "b", 'const b = "a"; // a\nlog(b);'),
    # A language with no scopes here: every use, as before.
    ("go", "func add(a int) int {\n\treturn a\n}\nfunc main() {\n\tad|d(1)\n}", "sum", "func sum(a int) int {\n\treturn a\n}\nfunc main() {\n\tsum(1)\n}"),
]


@node
def test_rename_takes_the_name_the_caret_is_on():
    got = run(_FUNCS, _body(), [["rename", ext, marked, new] for ext, marked, new, _ in CASES])
    for (ext, marked, _, want), text in zip(CASES, got, strict=True):
        assert text == want, (ext, marked)


def test_f2_and_find_uses_read_the_same_names():
    """Source text: both keys go through the lazy file, so the list and the rename agree."""
    tools = (JS / "documents-code-tools.js").read_text(encoding="utf-8")
    assert "documents-code-names.js" in tools
    assert "names.list()" in _function("docShowReferences")
    assert "docShowReferences.rename = () => docShowReferences((names) => names.rename());" in tools


