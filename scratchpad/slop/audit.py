"""Slop audit, the Python, comment, test, docs and wording half (L-general-6364). Reads only; deletes nothing.

    .venv/bin/python scratchpad/slop/audit.py OUT.jsonl     # every hit, one JSON object a line
    .venv/bin/python scratchpad/slop/sample.py OUT.jsonl    # counts, and a seeded random sample

A hit is {p: pattern, w: where, f: file, n: line, k: lines it covers, t: the words}.
"""
import ast
import collections
import hashlib
import io
import json
import re
import subprocess
import sys
import tokenize
import warnings
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
warnings.simplefilter("ignore", SyntaxWarning)
WORD = re.compile(r"[A-Za-z_]\w*")
STOP = set("a an the of to for in on and or is are be it its this that with as by from at we if then so any all each one".split())
#: A comment that tells what the code used to be, or who asked and when, and not what it does now.
HISTORY = re.compile(
    r"\bused to (?!it)|\bwas `|\bwere `|\bpreviously\b|\bno longer\b|\bReported as\b|\bthe owner, 20\d\d|\bowner, 20\d\d|"
    r"\bINBOX \d+|\bL-[a-z]+(?:-[a-z]+)*-\d+|\bL\d{3,4}\b|\bdecision \d+|\bmoved (?:here|out|from)\b|\b20\d\d-\d\d-\d\d\b", re.I)
#: Only a mark in a comment (a row number, a date), against a sentence that tells the past.
PAST = re.compile(r"\bused to (?!it)|\bwas `|\bwere `|\bpreviously\b|\bReported as\b|\bmoved (?:here|out|from)\b|"
                  r"\b(?:once|first) (?:held|was|were|did|had)\b|\bit was\b.{0,60}\b(?:until|when)\b", re.I)


#: Methods the standard library or the web framework calls by name.
PROTOCOL = {"handle_starttag", "handle_endtag", "handle_data", "handle_startendtag", "handle_comment", "log_message", "url_path_for", "create_module",
            "exec_module", "readinto", "find_spec", "capture_signals", "emit", "do_GET", "do_POST"}


def where(rel: str) -> str:
    return "docs" if rel.endswith(".md") else rel.split("/", 1)[0]


def tracked() -> list[str]:
    out = subprocess.check_output(["git", "ls-files"], cwd=ROOT, text=True).splitlines()
    skip = ("src/tessellate/vendor", "frontend/vendor", ".claude/skills")
    return [f for f in out if not f.startswith(skip) and Path(f).suffix in (".py", ".js", ".css", ".html", ".md")]


def stem(word: str) -> str:
    return re.sub(r"(?:ing|ed|es|s)$", "", word.lower()) if len(word) > 4 else word.lower()


def pieces(text: str) -> set[str]:
    """`wbZoomToFit(x)` as {wb, zoom, to, fit, x}, stemmed."""
    split = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", text).replace("_", " ")
    return {stem(w) for w in re.findall(r"[A-Za-z]+", split)}


def body_of(node) -> list:
    body = node.body
    if body and isinstance(body[0], ast.Expr) and isinstance(getattr(body[0], "value", None), ast.Constant) and isinstance(body[0].value.value, str):
        return body[1:]
    return body


class Shape(ast.NodeTransformer):
    """The same body with every local name and every literal blanked: what is left is the logic."""

    def __init__(self, names, literals):
        self.names, self.literals = names, literals

    def visit_Name(self, node):
        return ast.copy_location(ast.Name("_" if node.id in self.names else node.id, node.ctx), node)

    def visit_arg(self, node):
        node.annotation = None
        node.arg = "_"
        return node

    def visit_Constant(self, node):
        return ast.copy_location(ast.Constant("_"), node) if self.literals else node


def shape(node, literals: bool) -> str:
    copy = ast.parse(ast.unparse(node)).body[0]
    names = {a.arg for a in ast.walk(copy) if isinstance(a, ast.arg)}
    names |= {n.id for n in ast.walk(copy) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)}
    body = [Shape(names, literals).visit(s) for s in body_of(copy)]
    return hashlib.sha1("\n".join(ast.dump(s) for s in body).encode()).hexdigest()


def fixtures(tree, node) -> str:
    """What the names a test leans on are in its own file: two `said(...)` tests differ when `said` does."""
    names = {n.id for n in ast.walk(node) if isinstance(n, ast.Name)} | {a.arg for a in node.args.args}
    made = [d for d in tree.body if isinstance(d, (ast.FunctionDef, ast.Assign)) and (getattr(d, "name", None) in names or any(isinstance(t, ast.Name) and t.id in names for t in getattr(d, "targets", [])))]
    imports = [ast.unparse(d) for d in tree.body if isinstance(d, (ast.Import, ast.ImportFrom)) and any((a.asname or a.name) in names for a in d.names)]
    return "".join(ast.unparse(d) for d in made) + "".join(imports)


def cannot_fail(node) -> bool:
    """Only names, literals, `is` and and/or/not: nothing here can raise."""
    ok = (ast.Name, ast.Constant, ast.Load, ast.Store, ast.Assign, ast.Return, ast.BoolOp, ast.And, ast.Or, ast.Not, ast.UnaryOp,
          ast.Pass, ast.Expr, ast.Tuple, ast.List, ast.Dict, ast.IfExp, ast.Compare, ast.Is, ast.IsNot)
    return all(isinstance(n, ok) for n in ast.walk(node))


def python_file(rel: str) -> dict:
    text = (ROOT / rel).read_text(encoding="utf-8", errors="replace")
    hits, defs, shapes, w = [], [], [], where(rel)
    lines = text.splitlines()
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return {"hits": [], "defs": [], "shapes": []}

    def hit(p, n, k, t):
        hits.append({"p": p, "w": w, "f": rel, "n": n, "k": k, "t": " ".join(str(t).split())[:300]})

    asserting = {n.name for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and any(isinstance(x, (ast.Assert, ast.Raise)) for x in ast.walk(n))}
    asserting |= {a.asname or a.name for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) for a in n.names if (n.module or "").startswith("tests")}
    parents = {child: node for node in ast.walk(tree) for child in ast.iter_child_nodes(node)}
    for node in ast.walk(tree):
        for block in ("body", "orelse", "finalbody"):
            stmts = getattr(node, block, None)
            if isinstance(stmts, list):
                for i, s in enumerate(stmts[:-1]):
                    if isinstance(s, (ast.Return, ast.Raise, ast.Continue, ast.Break)):
                        rest = stmts[i + 1:]
                        if not any(isinstance(x, (ast.Yield, ast.YieldFrom)) for r in rest for x in ast.walk(r)):
                            hit("unreachable", rest[0].lineno, rest[-1].end_lineno - rest[0].lineno + 1, lines[rest[0].lineno - 1])
        if isinstance(node, ast.Try) and all(cannot_fail(s) for s in node.body):
            hit("guard-cannot-fail", node.lineno, node.end_lineno - node.lineno + 1, ast.unparse(node.body[0]))
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        size = node.end_lineno - node.lineno + 1
        body = body_of(node)
        parent = parents.get(node)
        top = isinstance(parent, ast.Module)
        doc = ast.get_docstring(node)
        test = node.name.startswith("test_") and Path(rel).name.startswith("test_")
        defs.append((node.name, node.lineno, size, top, isinstance(parent, ast.ClassDef), bool(node.decorator_list), rel))
        if re.search(r"_part_?\d+$|_step_?\d+$", node.name) and not test:
            hit("sliced-function", node.lineno, size, node.name)
        if doc and "\n" not in doc.strip():
            said = {stem(x) for x in re.findall(r"[A-Za-z]+", doc)} - STOP
            known = pieces(node.name) | {x for a in node.args.args for x in pieces(a.arg + " " + (ast.unparse(a.annotation) if a.annotation else ""))}
            known |= pieces(ast.unparse(node.returns)) if node.returns else set()
            if said and len(said) >= 2 and said <= known | {"return", "get", "retur"}:
                hit("docstring-restates-name", node.lineno, 1, f"{node.name}: {doc}")
        if len(body) == 1 and isinstance(body[0], ast.Return) and isinstance(body[0].value, ast.Call) and top and not node.decorator_list and not test:
            call, args = body[0].value, [a.arg for a in node.args.args + node.args.kwonlyargs]
            passed = [a.id for a in call.args if isinstance(a, ast.Name)] + [k.value.id for k in call.keywords if isinstance(k.value, ast.Name)]
            if passed == args and all(isinstance(x, (ast.Name, ast.Attribute, ast.Load)) for x in ast.walk(call.func)) and len(passed) == len(call.args) + len(call.keywords):
                hit("wrapper-adds-nothing", node.lineno, size, f"{node.name} -> {ast.unparse(call)}")
        if doc and not test and node.body[0].end_lineno - node.body[0].lineno >= 5:
            said_lines, code = node.body[0].end_lineno - node.body[0].lineno + 1, node.end_lineno - node.body[0].end_lineno
            if said_lines >= 2 * code:
                hit("comment-longer-than-code", node.lineno, said_lines, f"{node.name}: {said_lines} lines of words over {code} of code")
        if not test and size >= 6 and len(body) >= 2:
            shapes.append(("py-copy", shape(node, False), rel, node.lineno, size, node.name))
        if test:
            source = ast.unparse(node)
            shapes.append(("test-twice", shape(node, False) + "".join(ast.dump(d) for d in node.decorator_list) + fixtures(tree, node), rel, node.lineno, size, node.name))
            if not re.search(r"read_text|_text\(|css|CSS|_js\(|_read\(|_src\(|source", source):
                shapes.append(("test-table-by-hand", rel + shape(node, True) + ast.dump(node.args), rel, node.lineno, size, node.name))
            for a in ast.walk(node):
                if isinstance(a, ast.Compare) and isinstance(a.ops[0], ast.In) and isinstance(a.left, ast.Constant) and isinstance(a.left.value, str) and len(a.left.value) >= 40 and not re.match(r'[a-z-]+: |linear-gradient', a.left.value):
                    shapes.append(("test-same-words", hashlib.sha1(a.left.value.encode()).hexdigest() + node.name * 0, rel, a.lineno, 1, f"{node.name}: {a.left.value}"))
            asserts = [n for n in ast.walk(node) if isinstance(n, ast.Assert)]
            called = {n.func.id for n in ast.walk(node) if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)}
            crash = re.search(r"not_an?_error|never|without|does_not|not_crash|_no_|is_fine|refused|accepted|still|cannot|can_be|do_not|returns|harmless|twice", node.name)
            if not asserts and not crash and not called & asserting and not re.search(r"raises|assert|check|expect|verify|fail\(|warns|_run|run\(|must|harness|probe|same|holds|says", source):
                hit("test-asserts-nothing", node.lineno, size, node.name)
            for a in asserts:
                t = a.test
                same = isinstance(t, ast.Compare) and len(t.ops) == 1 and isinstance(t.ops[0], (ast.Eq, ast.Is)) and ast.dump(t.left) == ast.dump(t.comparators[0]) and not any(isinstance(x, ast.Call) for x in ast.walk(t))
                if (isinstance(t, ast.Constant) and t.value) or same or (isinstance(t, ast.Tuple) and t.elts):
                    hit("test-always-true", a.lineno, 1, ast.unparse(a))
            #: A test that reads the source's words and only asks whether some are there.
            if asserts and re.search(r"read_text\(|app_js_text\(|css_text\(|_js_text\(|\bsource\(|getsource\(", source) and all(
                isinstance(a.test, ast.Compare) and len(a.test.ops) == 1 and isinstance(a.test.ops[0], ast.In) and isinstance(a.test.left, ast.Constant) for a in asserts):
                hit("test-greps-source", node.lineno, size, f"{node.name}: {ast.unparse(asserts[0].test)}")
    try:
        comments = [(t.start[0], t.start[1], t.string.lstrip("#: ").strip()) for t in tokenize.generate_tokens(io.StringIO(text).readline) if t.type == tokenize.COMMENT]
    except (tokenize.TokenError, IndentationError):
        comments = []
    comment_hits(hit, [(n, n, c, not lines[n - 1][:col].strip()) for n, col, c in comments], lines)
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and ast.get_docstring(node):
            d = node.body[0]
            history(hit, d.lineno, d.end_lineno - d.lineno + 1, ast.get_docstring(node), "docstring")
    return {"hits": hits, "defs": defs, "shapes": shapes}


def volume(files: list[str]) -> None:
    """Printed, not a hit: how many lines are words and how many are code."""
    table = collections.defaultdict(lambda: [0, 0, 0])
    for rel in files:
        if not rel.endswith((".py", ".js", ".css")):
            continue
        text = (ROOT / rel).read_text(encoding="utf-8", errors="replace")
        row = table[where(rel) + Path(rel).suffix]
        said = set()
        if rel.endswith(".py"):
            said = {i for i, x in enumerate(text.splitlines(), 1) if x.lstrip().startswith("#")}
            for n in ast.walk(ast.parse(text)):
                if isinstance(n, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and ast.get_docstring(n):
                    said |= set(range(n.body[0].lineno, n.body[0].end_lineno + 1))
        else:
            for m in re.finditer(r"(?m)^[ \t]*(?:/\*[\s\S]*?\*/|//[^\n]*)", text):
                a = text.count("\n", 0, m.start()) + 1
                said |= set(range(a, a + m.group(0).count("\n") + 1))
        row[0] += text.count("\n")
        row[1] += len(said)
        row[2] += sum(1 for x in text.splitlines() if not x.strip())
    for k, (n, c, b) in sorted(table.items(), key=lambda x: -x[1][0]):
        print(f"{k:16} lines {n:7} words {c:7} ({c * 100 // max(1, n - b)}% of non-blank)")


def history(hit, n, k, text, _kind):
    """Counts whole blocks: the lines that go are the past-telling sentences' share."""
    if not HISTORY.search(text):
        return
    sentences = re.split(r"(?<=[.:;])\s+", text)
    past = [s for s in sentences if PAST.search(s)]
    if past:
        share = max(1, round(k * sum(map(len, past)) / max(1, len(text))))
        hit("history-in-comment", n, share, past[0])
    else:
        hit("tracker-number-in-comment", n, 1, HISTORY.search(text).group(0) + " | " + text[:200])


def comment_hits(hit, comments, lines):
    """`comments`: (first line, last line, words, stands on its own line)."""
    blocks = []
    for first, last, words, own in comments:
        if blocks and own and blocks[-1][3] and blocks[-1][1] == first - 1:
            blocks[-1] = (blocks[-1][0], last, blocks[-1][2] + " " + words, True)
        else:
            blocks.append((first, last, words, own))
    for first, last, words, own in blocks:
        history(hit, first, last - first + 1, words, "comment")
        if last - first or not words or re.match(r"noqa|type:|eslint|pragma|---|===|!", words):
            continue
        code = lines[first] if own and first < len(lines) else lines[first - 1].split(words[:12])[0]
        said = {stem(x) for x in re.findall(r"[A-Za-z]+", words)} - STOP
        #: Two words or more, all of them already in the code beside it.
        if len(said) >= 2 and code.strip() and len(said - pieces(code)) == 0:
            hit("comment-restates-line", first, 1, f"{words} || {code.strip()[:120]}")
        if re.match(r"(?:step \d|now we|first,? we|here we|helper (?:function|to)|initiali[sz]e the|loop (?:over|through)|import )", words, re.I):
            hit("comment-narrates", first, 1, f"{words} || {code.strip()[:120]}")


def text_comments(rel: str) -> list:
    """CSS and page-script comments. Strings are skipped by the token pattern, so a URL's // is not one."""
    hits, w = [], where(rel)
    text = (ROOT / rel).read_text(encoding="utf-8", errors="replace")

    def hit(p, n, k, t):
        hits.append({"p": p, "w": w + (" css" if rel.endswith("css") else " js"), "f": rel, "n": n, "k": k, "t": " ".join(str(t).split())[:300]})

    lines, found = text.splitlines(), []
    pattern = r"/\*[\s\S]*?\*/" if rel.endswith("css") else r"/\*[\s\S]*?\*/|(?<![:\"'`\\/])//[^\n]*|\"(?:\\.|[^\"\\\n])*\"|'(?:\\.|[^'\\\n])*'"
    starts = [0]
    for line in text.split("\n"):
        starts.append(starts[-1] + len(line) + 1)
    import bisect
    for m in re.finditer(pattern, text):
        s = m.group(0)
        if s[0] != "/":
            continue
        a, b = bisect.bisect_right(starts, m.start()), bisect.bisect_right(starts, m.end() - 1)
        found.append((a, b, re.sub(r"^\s*(?://:?|/?\*+/?)\s?|\*/", "", s, flags=re.M).strip(), not lines[a - 1][:m.start() - starts[a - 1]].strip()))
    comment_hits(hit, found, lines)
    return hits


FILLER = re.compile(r"\b(?:(?<!more )simply|easily|effortless(?:ly)?|seamless(?:ly)?|powerful|robust|blazing|intuitive|leverag\w+|elevate|"
                    r"supercharge\w*|delight\w*|successfully|in order to|please note|cutting.edge|world.class|empower\w*|streamlin\w*|"
                    r"comprehensive|game.chang\w*|at your fingertips|magic(?:al|ally)?)\b", re.I)


def wording(rel: str) -> list:
    """Words a person reads: the text of the page files, and quoted sentences in the page scripts and the server."""
    text, hits = (ROOT / rel).read_text(encoding="utf-8", errors="replace"), []

    def hit(p, pos, t):
        hits.append({"p": p, "w": where(rel), "f": rel, "n": text.count("\n", 0, pos) + 1, "k": 1, "t": " ".join(t.split())[:300]})

    if rel.endswith(".html"):
        clean = re.sub(r"<!--[\s\S]*?-->|<svg[\s\S]*?</svg>", lambda m: re.sub(r"[^\n]", " ", m.group(0)), text)
        spans = [(m.start(1), m.group(1)) for m in re.finditer(r">([^<>]*[A-Za-z][^<>]*)<", clean)]
        spans += [(m.start(1), m.group(1)) for m in re.finditer(r'(?:title|placeholder|aria-label|data-tip)="([^"]+)"', clean)]
    elif rel.endswith(".js"):
        clean = re.sub(r"/\*[\s\S]*?\*/|(?<![:\"'`\\/])//[^\n]*", lambda m: re.sub(r"[^\n]", " ", m.group(0)), text)
        spans = [(m.start(1), m.group(1)) for m in re.finditer(r"[\"'`]([A-Z][^\"'`\n]{14,})[\"'`]", clean)]
    else:
        spans = [(m.start(), m.group(0)) for m in re.finditer(r"[^\n]+", re.sub(r"```[\s\S]*?```", lambda m: re.sub(r"[^\n]", " ", m.group(0)), text))]
    for pos, words in spans:
        m = FILLER.search(words)
        if m:
            hit("filler-word", pos, f"[{m.group(0)}] {words}")
    return hits


def doc_repeats(files: list[str]) -> list:
    """A sentence of twenty words or more that stands in two places of the docs."""
    seen, hits = collections.defaultdict(list), []
    for rel in files:
        text = (ROOT / rel).read_text(encoding="utf-8", errors="replace")
        text = re.sub(r"```[\s\S]*?```", lambda m: re.sub(r"[^\n]", " ", m.group(0)), text)
        for para in re.finditer(r"(?:[^\n]+\n?)+", text):
            for s in re.split(r"(?<=[.;:])\s+", para.group(0)):
                words = re.findall(r"[\w']+", s.lower())
                if len(words) >= 20 and not re.search(r'moved to|HISTORY\.md|\bbuilt\b [0-9a-f]{7}', s, re.I):
                    seen[" ".join(words)].append((rel, text.count("\n", 0, para.start()) + 1, max(1, round(len(s) / 110)), s))
    for places in seen.values():
        for rel, n, k, s in places[1:]:
            hits.append({"p": "doc-sentence-repeated", "w": "docs", "f": rel, "n": n, "k": k, "t": f"also {places[0][0]}:{places[0][1]} | " + " ".join(s.split())[:200]})
    return hits


def main() -> None:
    files = tracked()
    py = [f for f in files if f.endswith(".py")]
    texts = {f: (ROOT / f).read_text(encoding="utf-8", errors="replace") for f in files}
    hits, defs, shapes = [], [], collections.defaultdict(list)
    with ProcessPoolExecutor(4) as pool:
        for r in pool.map(python_file, py, chunksize=40):
            hits += r["hits"]
            defs += r["defs"]
            for p, h, *rest in r["shapes"]:
                shapes[p, h].append(rest)
        for r in pool.map(text_comments, [f for f in files if f.endswith((".js", ".css"))], chunksize=20):
            hits += r
        for r in pool.map(wording, [f for f in files if f.endswith(".html") or f.startswith("frontend/js/") or (f.startswith("docs/") and f.endswith(".md") and "changelog" not in f and "roadmap" not in f and f != "CHANGELOG.md")], chunksize=20):
            hits += r
    #: Names by who says them: the product, its tests, its tools. A whole-word count, so a name in quotes, in an
    #: HTML handler, in a data attribute or in a getattr counts as a reader.
    says = {side: collections.Counter() for side in ("product", "tests", "tools", "docs")}
    for f, t in texts.items():
        side = "docs" if f.endswith(".md") else "product" if f.startswith(("src/", "frontend/", "migrations/", "packaging/", "docker/")) else "tests" if f.startswith("tests") else "tools"
        says[side].update(WORD.findall(t))
    #: `getattr(self, f"_do_{state}")`: every name with that start has a caller.
    built = {m for f, t in texts.items() if f.startswith("src/") for m in re.findall(r"getattr\([^,]+, f[\"'](\w+)\{", t)}
    where_defined = collections.Counter(d[0] for d in defs if d[6].startswith("src/"))
    for name, line, size, top, method, decorated, rel in defs:
        if not rel.startswith("src/") or name.startswith("__") or decorated or not (top or method):
            continue
        if method and (name in PROTOCOL or any(name.startswith(g) for g in built)):
            continue
        if says["product"][name] <= where_defined[name]:
            #: `forget_probe()`, `reset_jobs()`: how a test starts clean, not spare code.
            if re.match(r"_?(?:forget|reset|clear|close|wait|drain)_", name):
                continue
            only = "tests" if says["tests"][name] else "tools" if says["tools"][name] else ""
            p = "py-only-tests-call" if only else "py-uncalled"
            hits.append({"p": p, "w": "src", "f": rel, "n": line, "k": size, "t": f"{name} {'(method)' if method else ''} {only}"})
    #: A wrapper a test swaps out by name is a seam with a job.
    swapped = {m for f, t in texts.items() if f.startswith("tests/") for m in re.findall(r"[\"'.](\w+)[\"']", t)}
    hits = [h for h in hits if h["p"] != "wrapper-adds-nothing" or h["t"].split()[0] not in swapped]
    #: Scratch scripts no test, gate or workflow runs, by name.
    ran = "\n".join(t for f, t in texts.items() if f.startswith(("tests/", "scripts/")) and not f.endswith(".md"))
    ran += "\n".join(p.read_text() for p in [*(ROOT / ".github").rglob("*.yml"), *(ROOT / "scripts").glob("*.sh")])
    ran += "\n".join(t for f, t in texts.items() if f in ("CLAUDE.md", "docs/WORKING.md", "scratchpad/README.md") or f.startswith(".claude/"))

    def shared(f: str) -> bool:
        """Another scratch script loads it."""
        return any(re.search(r"(?:require\(|import |from |node |python3? )[^\n]*\b" + re.escape(Path(f).stem) + r"\b", t) for g, t in texts.items() if g != f and g.startswith("scratchpad/") and not g.endswith(".md"))

    for f, t in texts.items():
        if f.startswith("scratchpad/") and not f.startswith("scratchpad/slop/") and Path(f).suffix in (".py", ".js") and Path(f).name not in ran and not shared(f):
            hits.append({"p": "sweep-nothing-runs", "w": "scratchpad", "f": f, "n": 1, "k": t.count("\n"), "t": " ".join(t[:200].split())})
    for (p, _), places in shapes.items():
        if len(places) < (3 if p == "test-table-by-hand" else 2):
            continue
        for rel, line, size, name in places[1:]:
            hits.append({"p": p, "w": where(rel), "f": rel, "n": line, "k": size, "t": f"{name} x{len(places)}, first {places[0][0]}:{places[0][1]} {places[0][3]}"})
    volume(files)
    hits += doc_repeats([f for f in files if f.endswith(".md")])
    Path(sys.argv[1]).write_text("".join(json.dumps(h) + "\n" for h in hits))


if __name__ == "__main__":
    main()
