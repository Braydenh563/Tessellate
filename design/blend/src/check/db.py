# builds the Document block of blend.css from doc.css
S = __import__("os").environ["SCRATCH"] + ""
t = open(S + "/doc.css").read()
t = (
    t.replace("¶", ':root[data-design="blend"] #tab-documents')
    .replace("§", ':root[data-design="blend"] #doc-sidebar')
    .replace("~~", ':root[data-design="blend"] ')
)
p = "/home/user/tessellate/frontend/css/blend.css"
s = open(p).read()
M = "\n/* === A document: "
E = "\n/* === end of A document === */\n"
tail = ""
if M in s:
    a = s.index(M)
    tail = s[s.index(E, a) + len(E) :]
    s = s[:a]
open(p, "w").write(s.rstrip("\n") + "\n" + t.rstrip("\n") + E + tail)
