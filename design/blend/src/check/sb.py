# builds the Settings block of blend.css from set.css
S = __import__("os").environ["SCRATCH"] + ""
t = open(S + "/set.css").read()
R = ':root[data-design="blend"] #settings-modal'
t = t.replace("min-width: 819.98px", "min-width: 820px")
t = (
    t.replace("¶", R + " > .modal-card:not(.panel-sized-w)")
    .replace("§", R + " > .modal-card.card")
    .replace("@@", R)
    .replace("%%", ':root[data-design="blend"] :is(#settings-modal, #appearance-panel)')
    .replace("~~", ':root[data-design="blend"] ')
)
p = "/home/user/tessellate/frontend/css/blend.css"
s = open(p).read()
M = "\n/* === Settings: a list and its page"
E = "\n/* === end of Settings === */\n"
tail = ""
if M in s:
    a = s.index(M)
    tail = s[s.index(E, a) + len(E) :] if E in s[a:] else ""
    s = s[:a]
open(p, "w").write(s.rstrip("\n") + "\n" + t.rstrip("\n") + E + tail)
