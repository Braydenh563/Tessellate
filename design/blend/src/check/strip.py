"""strip.py css regex [--show]: drop every selector that matches, and any rule left with none; keeps everything else byte for byte."""

import re
import sys
from pathlib import Path


def split_top(s):
    out = []
    d = 0
    cur = ""
    for c in s:
        if c in "([":
            d += 1
        if c in ")]":
            d -= 1
        if c == "," and d == 0:
            out.append(cur)
            cur = ""
        else:
            cur += c
    return out + [cur]


def run(css, rx, shown):
    n = len(css)

    def block(i, end_at):
        out = ""
        while i < n:
            m = re.compile(r"\s+|/\*.*?\*/", re.S).match(css, i)
            if m:
                out += m.group()
                i = m.end()
                continue
            if css[i] == "}":
                return out, i + 1
            j = i
            while css[j] not in "{;}":
                if css.startswith("/*", j):
                    j = css.index("*/", j) + 2
                else:
                    j += 1
            if css[j] != "{":
                out += css[i : j + 1]
                i = j + 1
                continue
            head = css[i:j]
            if head.startswith(("@media", "@container", "@supports", "@layer")):
                body, k = block(j + 1, True)
                if re.sub(r"/\*.*?\*/", "", body, flags=re.S).strip():
                    out += head + "{" + body + "}"
                i = k
                continue
            d = 1
            k = j + 1
            while d:
                d += (css[k] == "{") - (css[k] == "}")
                k += 1
            if head.startswith("@"):
                out += css[i:k]
                i = k
                continue
            parts = split_top(head)
            keep = [p for p in parts if not rx.search(p)]
            if len(keep) == len(parts):
                out += css[i:k]
            else:
                shown.append((css.count("\n", 0, i) + 1, head.strip(), css[j:k]))
                if keep:
                    out += ",".join(keep).strip() + " " + css[j:k]
            i = k
        return out, i

    return block(0, False)[0]


if __name__ == "__main__":
    f = sys.argv[1]
    rx = re.compile(sys.argv[2])
    css = Path(f).read_text()
    shown = []
    new = run(css, rx, shown)
    if "--show" in sys.argv:
        for line, h, b in shown:
            print(line, re.sub(r':root\[data-design="blend"\]', "R", h), re.sub(r"\s+", " ", b))
    else:
        new = re.sub(r"\n[ \t]*\n[ \t]*\n+", "\n\n", new)
        Path(f).write_text(new)
        print(len(shown), "rules", css.count("\n") - new.count("\n"), "lines gone")
