"""The hashes of a page's inline scripts, for the Content-Security-Policy (`core/security.py` builds the policy).

Moved out of `security.py` whole (L624, a pure move); `security.inline_script_hashes` is still the name callers use.
"""

from __future__ import annotations

import hashlib
import re
from base64 import b64encode
from pathlib import Path

# **index.html has no inline script any more, and this machinery is what is
# left of the reason it does not.** The anti-flash theme bootstrap used to be
# an inline block here, allowed by the hash of its own contents. That worked,
# and it kept going wrong in the field: a hash is a second copy of the script,
# and any path that pairs one version of the page with the other version's
# header refuses it: reported as "[browser/csp] blocked script-src-elem:
# inline", which lands as the app opening in its default look with the saved
# theme never applied. The block now lives in `frontend/js/theme-boot.js`, which
# `script-src 'self'` covers unconditionally, and
# `test_static_freshness.py::test_the_page_has_no_inline_script_left` holds
# the page that way.
#
# This is kept rather than deleted because it is what makes that rule safe to
# rely on: if an inline block ever comes back, it is hashed and works, instead
# of being silently refused.
# Two loosenesses here were flagged by CodeQL (`py/bad-tag-filter`), and the
# *reported* risk does not apply while the real bug does, worth writing down
# so the next person does not re-litigate it.
#
# **Not an XSS filter.** This reads `frontend/index.html`, a file shipped with
# the app, to compute the hash of its own inline script. Nothing user-supplied
# reaches it, so "an attacker crafts markup that slips past the regex" has no
# route in. Parsing HTML with a regex is only defensible for exactly that
# reason.
#
# **But the failure mode is real, and it is a blank page.** If the pattern
# misses the script, its hash never enters the CSP and the browser refuses to
# run it: which is the pre-paint theme block, so the app opens unstyled. Both
# gaps below did that:
#
#   - `</script >`, HTML permits whitespace before the closing `>`, and the
#     old pattern required them adjacent, so the match failed outright.
#   - `src = "…"`, the old exclusion looked for `src=` with no spaces, so a
#     spaced attribute made an *external* script look inline and contributed a
#     hash of the empty string.
#
# `\s*` in both places closes them. It is still not an HTML parser and is not
# trying to be; it is a deliberately narrow reader of one known file.
_HTML_COMMENT = re.compile(rb"<!--.*?-->", re.DOTALL)
#: Not a `<script type="text/x-surface">`: a data block (a surface's markup kept as raw
#: text, settings-body.js) that no browser runs and `script-src` does not judge.
_INLINE_SCRIPT = re.compile(
    rb"<script(?![^>]*\ssrc\s*=)(?!\s+type=\"text/x-surface\"[\s>])[^>]*>(.*?)</script(?:\s+[^>]*)?>",
    re.DOTALL | re.IGNORECASE,
)


def inline_script_hashes(html_path: Path) -> list[str]:
    """CSP source expressions for every inline script in a page."""
    try:
        html = html_path.read_bytes()
    except OSError:
        return []
    # **Comments first, and this is not tidiness.** `_INLINE_SCRIPT` is a
    # regex, so a comment that merely *mentions* a script tag opens a match
    # for it: and because the pattern then runs to the next `</script`, it
    # swallows the real tags in between. Caught live: a comment added above
    # the head's own `<script src=…>` (explaining why the theme bootstrap is
    # a file rather than an inline block) produced one phantom hash and, in
    # doing so, hid the tag it was written about. A phantom hash is harmless
    # on its own; a real inline script hidden by one would be served with no
    # hash at all and refused by the browser, which is the exact failure this
    # module exists to prevent.
    html = _HTML_COMMENT.sub(b"", html)
    hashes = []
    for body in _INLINE_SCRIPT.findall(html):
        digest = hashlib.sha256(body).digest()
        hashes.append(f"'sha256-{b64encode(digest).decode('ascii')}'")
    return hashes
