import re
import sys
from pathlib import Path

sys.path.insert(0, "/home/user/tessellate")
from tests._css_buckets import split_candidate

f = "/home/user/tessellate/frontend/css/blend.css"
s = Path(f).read_text()


def split(x, sep=","):
    out = []
    d = 0
    c = ""
    for ch in x:
        if ch in "([":
            d += 1
        if ch in ")]":
            d -= 1
        if ch == sep and d == 0:
            out.append(c)
            c = ""
        else:
            c += ch
    return out + [c]


def last(sel):
    d = 0
    i = len(sel)
    while i > 0:
        ch = sel[i - 1]
        if ch in ")]":
            d += 1
        if ch in "([":
            d -= 1
        if d == 0 and ch in " >+~":
            break
        i -= 1
    return sel[:i], sel[i:]


def spec(a):
    a = a.strip()
    if re.search(r"[ >+~]", re.sub(r"\([^()]*\)", "", a)) or "(" in a:
        return None
    return (a.count("#"), len(re.findall(r"\.|\[|:(?!:)", a)), 1 if re.match(r"[a-z]", a) else 0)


n = 0
left = 0


def one(sel):
    global n, left
    if not split_candidate(sel):
        return [sel]
    pre, comp = last(sel)
    m = re.search(r":(is|where)\(", comp)
    # find closing
    d = 0
    for j in range(m.end() - 1, len(comp)):
        if comp[j] == "(":
            d += 1
        if comp[j] == ")":
            d -= 1
            if d == 0:
                break
    kind = m[1]
    args = [a.strip() for a in split(comp[m.end() : j])]
    rest = comp[: m.start()] + comp[j + 1 :]
    sp = {spec(a) for a in args}
    n += 1
    if len(args) < 2:
        left += 1
        return [sel]
    if kind == "is" and len(sp) == 1 and None not in sp:
        return [pre + a + rest for a in args]
    if kind == "is":
        return [f"{pre}:where({a}):is({', '.join(args)}){rest}" for a in args]
    left += 1
    return [sel]


def rule(m):
    ind = m[1]
    body = m[2]
    if body.lstrip().startswith("@") or "/*" in body:
        return m[0]
    out = []
    for x in split(body):
        out += one(re.sub(r"\s+", " ", x).strip())
    if out == [re.sub(r"\s+", " ", x).strip() for x in split(body)]:
        return m[0]
    return ind + (",\n" + ind).join(out) + " {"


s2 = re.sub(
    r"(?ms)/\*.*?\*/|^([ ]*)([^{};@/ \n][^{};@/]*?) \{",
    lambda m: m[0] if m[0][:2] == "/*" else rule(m),
    s,
)
print(n, left, len(s), len(s2))
Path(f).write_text(s2)
