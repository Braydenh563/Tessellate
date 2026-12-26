"""Source text: a number the help and the screens repeat is the one the code uses (the owner, 2026-12-22: nothing hard coded).

A sentence cannot read a constant, so this reads both: each row names the constant and the words that repeat it. Change
the constant and the row fails with the sentence to change. What can differ from one computer to the next (the port, the
capture keys) is not here: the screens read those.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from tessellate.ai import help_chat
from tessellate.ai.help_topics_more import TOPIC_META
from tessellate.api import chat_request, routes_auth, routes_settings
from tessellate.core import embedmodels_table, extras_table, hotkey, lantrust
from tessellate.entry import folder_sync
from tessellate.search import webstore

ROOT = Path(__file__).resolve().parents[1]
FRONT = ROOT / "frontend"


def _js(name: str, pattern: str) -> int:
    found = re.search(pattern, (FRONT / "js" / name).read_text(encoding="utf-8"))
    assert found, f"{name} no longer has {pattern}"
    return int(found[1].replace("_", ""))


def _limit(model, field: str, kind: str) -> int:  # noqa: ANN001  # a pydantic model
    return next(getattr(m, kind) for m in model.model_fields[field].metadata if hasattr(m, kind))



def _extra(size: str) -> str:
    """The table's own size, for a download the help names by its number."""
    sizes = {m[1] for e in extras_table.EXTRAS if (m := re.match(r"~([\d.]+ MB)", e.size))}
    assert size in sizes, f"no package is {size} any more: {sorted(sizes)}"
    return size


def _said(*places: str) -> str:
    text = []
    for place in places:
        if place.startswith("guide:"):
            topic = next(t for t in help_chat.HELP_TOPICS if t["id"] == place[6:])
            text.append(" ".join([topic["body"], *TOPIC_META.get(topic["id"], {}).get("steps", ())]))
        else:
            text.append(re.sub(r"\s+", " ", (FRONT / place).read_bytes().decode("utf-8")))
    return "\n".join(text)


SETTINGS = "surfaces/settings.html"
ROWS = [
    ("a recording saves", lambda: _js("meetings.js", r"MEETING_CHUNK_MS = (\d+)") // 1000, "every {} seconds", ["guide:voice"]),
    ("the network door closes unused", lambda: lantrust.UNUSED_DAYS, "unused for {} days", ["guide:lan-networks"]),
    ("the network door closes unused", lambda: lantrust.UNUSED_DAYS, "unused for {} days", ["js/lan-watch.js"]),
    ("a password's least length", lambda: routes_auth.NEW_PASSWORD_MIN_CHARS, "at least {} characters", ["index.html"]),
    ("a password's least length", lambda: routes_auth.NEW_PASSWORD_MIN_CHARS, "At least {} characters", [SETTINGS]),
    ("the sync passphrase", lambda: folder_sync.MIN_PASSPHRASE, "at least {} characters", ["guide:folder-sync"]),
    ("web pages are kept", lambda: webstore.KEEP_DAYS, "Keep pages I read for {} days", [SETTINGS]),
    ("the board and map undo", lambda: _js("whiteboard-undo.js", r"WB_UNDO_MAX = (\d+)"), "({} steps", ["guide:mind-map-controls"]),
    ("a PDF as pictures", lambda: _js("whiteboard-pdf.js", r"MAX_PAGES = (\d+)"), "first {} pages", ["guide:board-pdf"]),
    ("a question's length", lambda: f"{_limit(chat_request.ChatRequest, 'question', 'max_length'):,}", "{} characters", ["guide:chat-controls"]),
    ("the run limit", lambda: _js("documents-code-tools.js", r'"docRunTimeoutMs", (\d+)') // 1000, "({} seconds unless", ["guide:code-run"]),
    ("the search model", lambda: next(m.size for m in embedmodels_table.EMBED_MODELS if m.default).strip("~"), "({})", ["guide:app-packages"]),
    ("the search model", lambda: next(m.size for m in embedmodels_table.EMBED_MODELS if m.default).strip("~"), "{}, from huggingface.co", ["js/settings-packages.js"]),
    ("the second grammar checker", lambda: _extra("252 MB"), "({})", ["guide:package-models"]),
    ("Python lint", lambda: _extra("3.7 MB"), "a {} download", ["guide:code-lint"]),
    ("tool calling", lambda: _extra("36 MB"), "about {}", ["guide:needle"]),
    ("offline translation", lambda: _extra("27 MB"), "a {} download", ["guide:translate-offline"]),
    ("captions", lambda: _extra("32 MB"), "a {} English model", ["guide:live-captions"]),
    ("the natural voice", lambda: _extra("64 MB"), "a {} voice", ["guide:audio-overview"]),
    ("the capture key's default", lambda: hotkey.DEFAULT, "{} until you type another", ["guide:capture-anywhere"]),
    ("a light machine", lambda: _js("settings.js", r"hardwareConcurrency <= (\d+)"), "{} processor cores or", [SETTINGS]),
    ("a light machine", lambda: _js("settings.js", r"deviceMemory <= (\d+)"), "or {} GB of memory or less", [SETTINGS]),
    ("a light machine", lambda: _js("settings.js", r"deviceMemory <= (\d+)"), "or {} GB or fewer", ["guide:appearance"]),
]


@pytest.mark.parametrize(("what", "value", "words", "places"), ROWS, ids=lambda v: v if isinstance(v, str) else None)
def test_the_number_said_is_the_number_used(what, value, words, places):
    line = words.format(value())
    assert line in _said(*places), f"{what}: {places} should say “{line}”"


def test_the_question_limit_the_page_says_is_the_server_s():
    """The page says `chatTooLong.most` in its message (read, not typed); that number is the server's."""
    page = re.search(r"chatTooLong\.most = (\d+e\d+|\d+);", (FRONT / "js" / "chat-edit.js").read_text(encoding="utf-8"))
    assert float(page[1]) == _limit(chat_request.ChatRequest, "question", "max_length")


def test_the_filing_wait_says_the_range_the_server_takes():
    low, high = (_limit(routes_settings.PreferencesBody, "filing_wait_seconds", k) for k in ("ge", "le"))
    page = _said(SETTINGS)
    assert f"{low} to {high} seconds" in page and f'id="pref-filing-wait" min="{low}" max="{high}"' in page


def test_what_differs_by_computer_is_read_not_typed():
    """The port moves when another notebook holds it (`lan_port_candidates`), and the capture key is the person's own."""
    assert "port 8443" not in _said(SETTINGS) + "".join(t["body"] for t in help_chat.HELP_TOPICS)
    assert hotkey.DEFAULT not in _said("js/usage-ledger.js", SETTINGS)
