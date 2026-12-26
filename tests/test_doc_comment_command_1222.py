"""The document command "Comment on the selection" leaves a remark on the
selected words. It ran the Ctrl+/ line toggle instead, which wrapped the whole
paragraph in `<!-- -->` and hid it, while the remark had no command at all."""

import re

from tests._app_js import JS_DIR

TABLE = (JS_DIR / "documents-commands.js").read_text(encoding="utf-8").split("const DOC_COMMANDS = appName.live([")[1]


def _row(command: str) -> str:
    match = re.search(r'\{ id: "' + command + r'",.*?run: [^\n]*', TABLE, re.S)
    assert match, command
    return match.group(0)


def test_comment_on_the_selection_is_the_remark():
    row = _row("comment")
    assert 'applyMarkdown("annotate")' in row
    assert "toggleDocComment" not in row and "Ctrl+/" not in row


def test_ctrl_slash_says_what_it_does_to_the_line():
    row = _row("hide-line")
    assert 'keys: "Ctrl+/"' in row and "toggleDocComment(" in row
    assert "selection" not in row.split("run:")[0]
