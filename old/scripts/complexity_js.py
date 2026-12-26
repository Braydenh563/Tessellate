"""Cyclomatic complexity of every function in `frontend/js` (L-general-668).

    python scripts/complexity_js.py              # functions over the bound, worst first, with their lines
    python scripts/complexity_js.py --seed       # print the seed `tests/complexity_js_seed.json` holds

The Python ratchet (`scripts/complexity.py`) has `ast`; the frontend has no
parser in CI (no npm install), so this is a small lexer with no dependency:
comments, strings, template literals and regular expressions are skipped,
then braces are matched. A brace opens a function body after `=>`, after
`function (...)`, or after `name(...)` that is not `if`, `for`, `while`,
`switch`, `catch` or `with` (a method). Complexity is 1 plus each `if`,
`for`, `while`, `case`, `catch`, `?` (a ternary), `?.`, `&&`, `||`, `??` and
their assignment forms, not counting nested function bodies: ESLint 10's
`complexity` rule without its default-parameter count, so a number sits at or
a little under ESLint's. Length is the body's lines, first to last brace,
the same as ESLint's `max-lines-per-function` (which skips a file's wrapping
`(function () { ... })()`); the length ratchet is `tests/test_js_function_size.py`.
Measured 2026-12-21 against ESLint 10.1 (`complexity` 25): 336 functions over
here, 347 there, 331 in both.

A function is keyed `file::name#k` (k counts the earlier functions of that
name in the file), so a key survives lines moving above it.
`tests/test_complexity_js.py` ratchets the seed: no new function over the
bound, none in the seed grows, and a seed entry that shrank under the bound
or is gone must be deleted. It replaced the branch count that folded nested
functions into their parent at 60 (`test_js_branch_count`, L-general-522).
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "frontend" / "js"
MAX_COMPLEXITY = 25

_CONTROL = {"if", "for", "while", "switch", "catch", "with", "function", "return", "typeof", "await", "new", "do"}
_DECISION_WORDS = {"if", "for", "while", "case", "catch"}
_DECISION_OPS = {"&&", "||", "??", "?", "?.", "&&=", "||=", "??="}
#: After these a `/` starts a regular expression, not a division.
_REGEX_AFTER_WORDS = {"return", "typeof", "case", "do", "else", "in", "of", "new", "delete", "void", "throw", "instanceof", "yield", "await"}
_PUNCT = sorted(
    ["=>", "&&=", "||=", "??=", "&&", "||", "??", "?.", "===", "!==", "==", "!=", "<=", ">=", "...", "**=", "**",
     "<<=", ">>>=", ">>=", "<<", ">>>", ">>", "++", "--", "+=", "-=", "*=", "/=", "%=", "&=", "|=", "^="],
    key=len,
    reverse=True,
)
#: The same, longest first, in one match (62 million `startswith` calls over the app's scripts before). `?.` before a
#: digit is a ternary and a number (`a ?.5 : 1`), so it is not one token there.
_PUNCT_RE = re.compile("|".join(re.escape(p) + (r"(?!\d)" if p == "?." else "") for p in _PUNCT))
_WORD = re.compile(r"[A-Za-z_$][\w$]*")
_NUMBER = re.compile(r"\d[\w.]*|\.\d[\w]*")


def tokens(text: str) -> list[tuple[str, int]]:
    """(token, line) for every word and operator; strings, comments and regexes dropped."""
    out: list[tuple[str, int]] = []
    i, n, line = 0, len(text), 1
    braces: list[str] = []  # "{" or "${" frames, so a template's `}` resumes the template
    while i < n:
        c = text[i]
        if c == "\n":
            line += 1
            i += 1
            continue
        if c in " \t\r":
            i += 1
            continue
        if text.startswith("//", i):
            j = text.find("\n", i)
            i = n if j < 0 else j
            continue
        if text.startswith("/*", i):
            j = text.find("*/", i + 2)
            j = n if j < 0 else j + 2
            line += text.count("\n", i, j)
            i = j
            continue
        if c in "'\"":
            j = i + 1
            while j < n and text[j] != c and text[j] != "\n":
                j += 2 if text[j] == "\\" else 1
            out.append(("str", line))
            i = j + 1
            continue
        if c == "`" or (c == "}" and braces and braces[-1] == "${"):
            if c == "}":
                braces.pop()
            i, line = _template(text, i + 1, line, braces)
            out.append(("str", line))
            continue
        if c == "/" and _regex_may_start(out):
            j = i + 1
            klass = False
            while j < n and text[j] != "\n":
                if text[j] == "\\":
                    j += 2
                    continue
                if text[j] == "[":
                    klass = True
                elif text[j] == "]":
                    klass = False
                elif text[j] == "/" and not klass:
                    break
                j += 1
            j += 1
            while j < n and (text[j].isalpha()):
                j += 1
            out.append(("re", line))
            i = j
            continue
        m = _WORD.match(text, i)
        if m:
            out.append((m.group(), line))
            i = m.end()
            continue
        m = _NUMBER.match(text, i)
        if m:
            out.append(("num", line))
            i = m.end()
            continue
        m = _PUNCT_RE.match(text, i)
        if m:
            out.append((m.group(), line))
            i = m.end()
            continue
        if c == "{":
            braces.append("{")
        elif c == "}" and braces:
            braces.pop()
        out.append((c, line))
        i += 1
    return out


def _template(text: str, i: int, line: int, braces: list[str]) -> tuple[int, int]:
    """Skip a template's text from `i` to its closing backtick or a `${`; the new index and line."""
    n = len(text)
    while i < n:
        c = text[i]
        if c == "\\":
            i += 2
            continue
        if c == "\n":
            line += 1
        elif c == "`":
            return i + 1, line
        elif c == "$" and i + 1 < n and text[i + 1] == "{":
            braces.append("${")
            return i + 2, line
        i += 1
    return n, line


def _regex_may_start(out: list[tuple[str, int]]) -> bool:
    if not out:
        return True
    prev = out[-1][0]
    if prev in ("num", "str", "re", ")", "]", "}"):
        return False
    if _WORD.fullmatch(prev):
        return prev in _REGEX_AFTER_WORDS
    return True


def functions(text: str) -> list[dict]:
    """Every function body: name, first line, lines, complexity. An arrow with
    an expression body is a function too, ending at the `,` `;` or closing
    bracket of its own nesting depth, so its `&&` is not its parent's."""
    toks = tokens(text)
    found: list[dict] = []
    stack: list[dict | None] = []  # per open brace: the function it opens, or None
    parens: list[int] = []  # token index of each open "("
    last_close: tuple[int, int] | None = None  # (index of ")", index of its "(")
    current: list[dict] = []
    depth = 0  # (, [ and { open, for the expression arrows' ends
    for k, (tok, line) in enumerate(toks):
        while current and current[-1].get("depth") is not None and (
            (tok in (")", "]", "}") and depth - 1 < current[-1]["depth"])
            or (tok in (",", ";") and depth == current[-1]["depth"])
        ):
            done = current.pop()
            done["lines"] = line - done["line"] + 1
        if tok in ("(", "[", "{"):
            depth += 1
        elif tok in (")", "]", "}"):
            depth -= 1
        if tok == "(":
            parens.append(k)
        elif tok == ")":
            last_close = (k, parens.pop()) if parens else None
        elif tok == "{":
            fn = _opens_function(toks, k, last_close)
            if fn is not None:
                fn.update(line=line, cx=1)
                current.append(fn)
                found.append(fn)
            stack.append(fn)
        elif tok == "}":
            fn = stack.pop() if stack else None
            if fn is not None:
                fn["lines"] = line - fn["line"] + 1
                current.pop()
        elif tok == "=>" and k + 1 < len(toks) and toks[k + 1][0] != "{":
            fn = {"name": _arrow_name(toks, k), "line": line, "cx": 1, "depth": depth}
            current.append(fn)
            found.append(fn)
        elif current and (tok in _DECISION_OPS or tok in _DECISION_WORDS):
            current[-1]["cx"] += 1
    return found


def _opens_function(toks: list[tuple[str, int]], k: int, last_close: tuple[int, int] | None) -> dict | None:
    prev = toks[k - 1][0] if k else ""
    if prev == "=>":
        return {"name": _arrow_name(toks, k - 1)}
    if prev != ")" or last_close is None or last_close[0] != k - 1:
        return None
    open_at = last_close[1]
    before = toks[open_at - 1][0] if open_at else ""
    if before == "function":
        return {"name": _assigned_name(toks, open_at - 1) or "<anonymous>"}
    if before == "*" and open_at > 1 and toks[open_at - 2][0] == "function":
        return {"name": _assigned_name(toks, open_at - 2) or "<anonymous>"}
    if _WORD.fullmatch(before) and before not in _CONTROL:
        two_back = toks[open_at - 2][0] if open_at > 1 else ""
        if two_back == "." or (two_back and _WORD.fullmatch(two_back) and two_back not in {"function", "async", "get", "set", "static"}):
            return None  # a call followed by a block (`foo.bar(x) {` cannot occur) or `new Foo() {}`
        return {"name": before}
    return None


def _assigned_name(toks: list[tuple[str, int]], at: int) -> str:
    """`function name(`, or the `x` of `x = function (` / `x: function (`."""
    nxt = toks[at + 1][0] if at + 1 < len(toks) else ""
    if _WORD.fullmatch(nxt):
        return nxt
    j = at - 1
    if j >= 0 and toks[j][0] == "async":
        j -= 1
    if j >= 1 and toks[j][0] in ("=", ":") and _WORD.fullmatch(toks[j - 1][0]):
        return toks[j - 1][0]
    return ""


def _arrow_name(toks: list[tuple[str, int]], arrow: int) -> str:
    """The `x` of `x = (...) =>`, `x: (...) =>`, `x = async y =>`; else `<arrow>`."""
    j = arrow - 1
    if j >= 0 and toks[j][0] == ")":
        depth = 0
        while j >= 0:
            if toks[j][0] == ")":
                depth += 1
            elif toks[j][0] == "(":
                depth -= 1
                if depth == 0:
                    break
            j -= 1
    j -= 1
    if j >= 0 and toks[j][0] == "async":
        j -= 1
    if j >= 1 and toks[j][0] in ("=", ":") and _WORD.fullmatch(toks[j - 1][0]):
        return toks[j - 1][0]
    return "<arrow>"


def measure(root: Path = JS) -> dict[str, dict]:
    """`file::name#k` -> {"line", "lines", "cx"} for every function under `root`."""
    out: dict[str, dict] = {}
    for path in sorted(root.rglob("*.js")):
        rel = path.relative_to(root).as_posix()
        seen: dict[str, int] = {}
        for fn in functions(path.read_text(encoding="utf-8")):
            name = fn["name"]
            k = seen.get(name, 0)
            seen[name] = k + 1
            out[f"{rel}::{name}#{k}"] = {"line": fn["line"], "lines": fn.get("lines", 0), "cx": fn["cx"]}
    return out


def over(measured: dict[str, dict]) -> dict[str, int]:
    """The functions over the bound, as the seed records them: key -> complexity."""
    return {key: fn["cx"] for key, fn in measured.items() if fn["cx"] > MAX_COMPLEXITY}


def main(argv: list[str]) -> int:
    measured = measure()
    found = over(measured)
    if "--seed" in argv:
        print(json.dumps(dict(sorted(found.items())), indent=1))
        return 0
    for key, cx in sorted(found.items(), key=lambda kv: -kv[1]):
        print(f"{cx:4d} {measured[key]['lines']:5d}  {key}")
    print(f"{len(found)} functions over complexity {MAX_COMPLEXITY}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
