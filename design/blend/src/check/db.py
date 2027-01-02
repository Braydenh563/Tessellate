from pathlib import Path

# builds the Document block of blend.css from doc.css
S = __import__("os").environ["SCRATCH"] + ""
t = Path(S + "/doc.css").read_text()
t = (
    t.replace("¶", ':root[data-design="blend"] #tab-documents')
    .replace("§", ':root[data-design="blend"] #doc-sidebar')
    .replace("~~", ':root[data-design="blend"] ')
)
p = "/home/user/tessellate/frontend/css/blend.css"
s = Path(p).read_text()
M = "\n/* === A document: "
E = "\n/* === end of A document === */\n"
tail = ""
if M in s:
    a = s.index(M)
    tail = s[s.index(E, a) + len(E) :]
    s = s[:a]
Path(p).write_text(s.rstrip("\n") + "\n" + t.rstrip("\n") + E + tail)
