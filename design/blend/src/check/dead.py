import re
from pathlib import Path

import glob

css = Path("frontend/css/blend.css").read_text()
js = "".join(
    Path(p).read_text()
    for p in glob.glob("frontend/js/*.js")
    + glob.glob("frontend/surfaces/*.html")
    + ["frontend/index.html"]
)
names = set(re.findall(r"[.#]((?:blend|is|has)-[a-z0-9-]+)", css))
print(
    sorted(
        n
        for n in names
        if not re.search(re.escape(n) + r"(?![a-z0-9-])", js)
        and not re.search(
            re.escape(n.split("-")[0] + "-" + "-".join(n.split("-")[1:-1]) + "-$"), js
        )
    )
)
