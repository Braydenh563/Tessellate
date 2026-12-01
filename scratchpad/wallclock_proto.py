import ast
from pathlib import Path

CLK = {"perf_counter", "monotonic", "time", "perf_counter_ns", "monotonic_ns", "process_time"}


def isclock(n):
    return (
        isinstance(n, ast.Call)
        and isinstance(n.func, (ast.Attribute, ast.Name))
        and (n.func.attr if isinstance(n.func, ast.Attribute) else n.func.id) in CLK
        and (not isinstance(n.func, ast.Attribute) or getattr(n.func.value, "id", "") in {"time"})
    )


tot = 0
files = {}
for p in sorted(Path("tests").glob("*.py")):
    if p.name in {"_clock.py", "test_fixed_clock_lint.py"}:
        continue
    t = ast.parse(p.read_text())
    for fn in [n for n in ast.walk(t) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]:
        names = set()
        for n in ast.walk(fn):
            if isinstance(n, ast.Assign) and any(isclock(x) for x in ast.walk(n.value)):
                for tg in n.targets:
                    if isinstance(tg, ast.Name):
                        names.add(tg.id)

        def clocky(e):
            return any(
                isclock(x) or (isinstance(x, ast.Name) and x.id in names) for x in ast.walk(e)
            )

        diffs = {
            id(n)
            for n in ast.walk(fn)
            if isinstance(n, ast.BinOp)
            and isinstance(n.op, ast.Sub)
            and clocky(n.left)
            and clocky(n.right)
        }
        dn = set()
        for n in ast.walk(fn):
            if isinstance(n, ast.Assign) and any(id(x) in diffs for x in ast.walk(n.value)):
                for tg in n.targets:
                    if isinstance(tg, ast.Name):
                        dn.add(tg.id)
        for n in ast.walk(fn):
            if isinstance(n, ast.Compare):
                if any(
                    (id(x) in diffs) or (isinstance(x, ast.Name) and x.id in dn)
                    for x in ast.walk(n)
                ):
                    if (
                        any(
                            isinstance(c, ast.Constant) and isinstance(c.value, (int, float))
                            for c in [n.left, *n.comparators]
                        )
                        or True
                    ):
                        files.setdefault(p.name, []).append(n.lineno)
print(len(files), sum(map(len, files.values())))
for f, lines in files.items():
    print(f, lines)
