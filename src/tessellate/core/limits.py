"""Limits, sizes and counts that a person is told (L-general-8601): the one place
each is read from. `/auth/status` hands them to the page as `limits`, and the
Guide writes one as `{limit:name}` (`fill`, called by `shortcut_keys.fill`).
`tests/test_typed_limits.py` fails on one typed by hand."""

from __future__ import annotations

import re

from tessellate.entry.cleantext import CATEGORY_NAME_MAX

#: A new password's fewest characters (SEC-17; `routes_auth`).
PASSWORD_MIN = 8
#: The most one upload keeps (`routes_files.MAX_FILE_BYTES`).
UPLOAD_MB = 50
#: The largest citation style file that can be added (`core/citation_styles.py`).
STYLE_FILE_MB = 1
#: Notes one merge takes (`routes_duplicates`).
MERGE_MAX = 20
#: Files one import from another app takes (`routes_import`); a vault of more sends only what its notes point at.
IMPORT_FILES = 5000
#: A persona's thinking words: how many, and how long each (`routes_settings`).
WORDS_MIN = 8
WORDS_MAX = 40
WORD_CHARS = 40
#: What the built-in search engine holds in memory while the app is open, measured.
ENGINE_MEMORY_MB = 300
#: And the app alone, with Ollama holding the models.
APP_MEMORY_MB = 100
#: The longest question one chat turn takes (`api/chat_request.py`).
QUESTION_MAX = 20_000
#: A folder sync passphrase's fewest characters (`entry/folder_sync.py`).
MIN_PASSPHRASE = 8
#: The most notes one sentence changes at once (`ai/set_acts.py`, `ai/commands.py`): more is a clear-out, which has a page of its own.
CHANGE_MAX = 50
#: Days a deleted thing can still be brought back (`undo_bin.KEEP_DAYS`; held here, or the Guide's words load the database).
UNDO_KEEP_DAYS = 14
#: Chats the sidebar lists for a search (`chat-order.js`).
CHATS_FOUND = 32
#: The page's own templates (capture-ask.js `BUILTIN_TEMPLATES`); routes_settings reads this, so the set has one home and no import cycle.
BUILTIN_TEMPLATE_NAMES = frozenset({
    "Journal", "Daily plan", "Weekly review", "Meeting", "Project", "Decision", "Idea", "Book notes", "Class notes", "Trip", "Recipe", "Contact",
})

_TOKEN = re.compile(r"\{(limit|size|disk):([a-z_-]+)\}")
_MEASURE = r"([\d.]+ [KMG]B)"


def _bare(size: str) -> str:
    """A catalogue size ("~67 MB") as a sentence says it."""
    return size.lstrip("~")


def values() -> dict[str, int | str]:
    """Every limit by name. Imported where it is read: the tables live above this module."""
    from tessellate.core import embedmodels, embedmodels_table, lantrust, usage

    default = next(m for m in embedmodels_table.EMBED_MODELS if m.default)
    ollama = next(m for m in embedmodels_table.OLLAMA_EMBED_MODELS if m.name == "nomic-embed-text")
    both = sum(float(package_size(extra).split()[0]) for extra in ("speakers", "speakermodels"))
    return {
        "speakers_size": f"about {round(both / 10) * 10} MB",
        "password_min": PASSWORD_MIN,
        "question_max_words": f"{QUESTION_MAX:,}",
        "question_max": QUESTION_MAX,
        "category_name_max": CATEGORY_NAME_MAX,
        "import_files": IMPORT_FILES,
        "engine_memory_mb": ENGINE_MEMORY_MB,
        "app_memory_mb": APP_MEMORY_MB,
        "upload_mb": UPLOAD_MB,
        "style_file_mb": STYLE_FILE_MB,
        "merge_max": MERGE_MAX,
        "change_max": CHANGE_MAX,
        "chats_found": CHATS_FOUND,
        "words_min": WORDS_MIN,
        "words_max": WORDS_MAX,
        "word_chars": WORD_CHARS,
        "lan_unused_days": lantrust.UNUSED_DAYS,
        "undo_keep_days": UNDO_KEEP_DAYS,
        "unused_days": usage.UNUSED_DAYS,
        "passphrase_min": MIN_PASSPHRASE,
        "search_download": embedmodels.download_words(default),
        "search_model_size": _bare(default.size),
        "ollama_embed_size": _bare(ollama.size),
        "templates": len(BUILTIN_TEMPLATE_NAMES),
    }


def package_size(extra: str, on_disk: bool = False) -> str:
    """A package's download size (or what it takes on disk) from its row in Settings, Packages."""
    from tessellate.core import extras_table

    size = next(e.size for e in extras_table.EXTRAS if e.id == extra)
    return re.search(_MEASURE + (" on disk" if on_disk else ""), size)[1]


def fill(text: str) -> str:
    """`{limit:name}` and `{size:package}` written as their values; an unknown name raises, so a typo fails a test."""
    if not _TOKEN.search(text):
        return text
    now = values()
    return _TOKEN.sub(lambda m: str(now[m[2]]) if m[1] == "limit" else package_size(m[2], m[1] == "disk"), text)
