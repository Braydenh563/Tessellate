"""Resolve every conflict hunk of one file after a worker merge.

Usage: python scratchpad/hub/resolve.py FILE MODE, MODE one of ours, theirs, both.
Hubs use both for CHANGELOG.md and HISTORY.md, and ours for LEDGER.md followed by
`python scripts/ledger.py counts`, only when every LEDGER hunk is the counts table
(look first: a hunk of rows needs both).
"""

import re
import sys

CONFLICT = re.compile(r"<<<<<<< [^\n]*\n(.*?)=======\n(.*?)>>>>>>> [^\n]*\n", re.S)
PICK = {
    "ours": lambda m: m.group(1),
    "theirs": lambda m: m.group(2),
    "both": lambda m: m.group(1) + m.group(2),
}


def main() -> None:
    path, mode = sys.argv[1], sys.argv[2]
    with open(path, encoding="utf-8") as fh:
        text = fh.read()
    text = CONFLICT.sub(PICK[mode], text)
    if "<<<<<<<" in text:
        sys.exit(f"{path}: a conflict hunk is left (a diff3 base section?)")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)


if __name__ == "__main__":
    main()
