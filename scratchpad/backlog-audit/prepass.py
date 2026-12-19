"""BACKLOG pre-pass: one row per entry with an id, flags, and near-duplicates."""
import re, sys, json, pathlib
from rapidfuzz import fuzz
src = pathlib.Path("docs/roadmap/BACKLOG.md").read_text(encoding="utf-8").splitlines()
rows, sec, sub, cur = [], "0", "", None
def flush():
    global cur
    if cur: rows.append(cur)
    cur = None
for n, line in enumerate(src, 1):
    m = re.match(r"^## +(.*)", line)
    if m:
        flush(); title = m.group(1).strip(); k = re.match(r"§?(\d+[a-z]?)[.:]?\s", title)
        sec = k.group(1) if k else re.sub(r"\W+", "-", title.lower())[:16]; sectitle = title; sub = ""; count = 0; continue
    m = re.match(r"^### +(.*)", line)
    if m: flush(); sub = m.group(1).strip(); continue
    m = re.match(r"^(\s*)(?:[-*]|\d+\.)\s+(.*)", line)
    if m and len(m.group(1)) <= 1:
        flush(); cur = {"line": n, "sec": sec, "sectitle": sectitle if sec != "0" else "", "sub": sub, "text": m.group(2)}
    elif m and cur: cur["text"] += " / " + m.group(2).strip()
    elif cur and line.strip() and not line.startswith(("#", ">", "|", "---")): cur["text"] += " " + line.strip()
    elif not line.strip(): flush()
flush()
per = {}
for r in rows:
    per[r["sec"]] = per.get(r["sec"], 0) + 1; r["id"] = f"BL-{r['sec']}-{per[r['sec']]}"
    t = r["text"]
    struck = sum(len(x) for x in re.findall(r"~~(.*?)~~", t))
    r["struck"] = struck > 0.5 * len(re.sub(r"\s+", " ", t)) or t.lstrip().startswith("~~")
    r["built_word"] = bool(re.search(r"\b(done|built|shipped|landed)\b[^.]{0,40}(HISTORY|see )|✅|\*\*Done", t, re.I))
    r["points"] = sorted(set(re.findall(r"(?:[A-Z_]+_PLAN(?:\.md)?|L-[a-z-]+-\d+|HISTORY\.md|INBOX \d+)", t)))
    r["norm"] = re.sub(r"[^a-z0-9 ]+", " ", re.sub(r"~~|\*\*|`", "", t.lower()))[:400]
dups = []
for i, a in enumerate(rows):
    for b in rows[i + 1:]:
        s = fuzz.token_set_ratio(a["norm"][:200], b["norm"][:200])
        if s >= 80 and min(len(a["norm"]), len(b["norm"])) > 40: dups.append((s, a["id"], b["id"]))
out = pathlib.Path(sys.argv[1])
json.dump(rows, (out / "entries.json").open("w"), indent=0)
with (out / "entries.tsv").open("w") as f:
    f.write("id\tline\tsection\tstruck\tbuilt_word\tpoints\ttext\n")
    for r in rows: f.write(f"{r['id']}\t{r['line']}\t{r['sectitle'][:50]}\t{int(r['struck'])}\t{int(r['built_word'])}\t{','.join(r['points'])}\t{r['text'][:300]}\n")
with (out / "dups.tsv").open("w") as f:
    for s, a, b in sorted(dups, reverse=True): f.write(f"{s:.0f}\t{a}\t{b}\n")
print(len(rows), "entries;", sum(r["struck"] for r in rows), "struck;", sum(r["built_word"] for r in rows), "say built;", sum(bool(r["points"]) for r in rows), "point elsewhere;", len(dups), "near-duplicate pairs;", len(per), "sections")
