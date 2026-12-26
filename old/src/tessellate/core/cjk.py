"""Scripts written without spaces between words (notes audit 1031, N2 and N15).

The index's tokenizer reads a whole run of Japanese or Chinese as one token, so
a word inside it was never found, and a split on whitespace counts a Japanese
note as "1 word". Two helpers, one rule each: `has` says a term needs a
substring match, and `word_count` counts an ideograph or kana as a word of its
own while every other script is still counted by its spaces.
"""

from __future__ import annotations

import re

from tessellate.core import text_memo
from tessellate.core.lazyre import lazy_compile

#: Han, kana, and the scripts that put no space between words (Thai, Lao,
#: Khmer, Myanmar); Hangul too, for search only: it has spaces, but its
#: particles are glued on ("골프를"), so a word is still a substring of a token.
_UNSEGMENTED = lazy_compile(
    "[က-႟ក-៿฀-໿⺀-⿟぀-ヿ㄰-㆏ㇰ-ㇿ"
    "㐀-䶿一-鿿가-힯豈-﫿ｦ-ﾟ]"
)
#: What counts one by one in a word count: Han and kana (Hangul and the
#: south-east Asian scripts are not counted by character).
_PER_CHARACTER = lazy_compile("[⺀-⿟぀-ヿㇰ-ㇿ㐀-䶿一-鿿豈-﫿ｦ-ﾟ]")
#: Ignored: the long-vowel mark, the middle dot, CJK punctuation, and full-width punctuation
#: (the colon, comma, brackets and so on; full-width letters and digits stay words).
_IGNORED = lazy_compile(r"[ー・\u3000-\u303f\uff01-\uff0f\uff1a-\uff20\uff3b-\uff40\uff5b-\uff65]")


def has(text: str) -> bool:
    """True when the text holds a script a word of it cannot be tokenised from."""
    return bool(_UNSEGMENTED.search(text or ""))


def word_count(text: str) -> int:
    """Words in the text: each Han or kana character is one, the rest by spaces."""
    text = text or ""
    if not has(text):
        return len(text.split())
    text = _IGNORED.sub(" ", text)
    return len(_PER_CHARACTER.findall(text)) + len(_PER_CHARACTER.sub(" ", text).split())


#: The editor's `docPlainText` (frontend/js/documents-prose.js), step for step: prose only, so the markers that are
#: not words (fences, front matter, comments, image and link targets, URLs, list and heading marks) are not counted.
#: The last part of each is what a match cannot do without: a text holding none of them skips the scan, which is most
#: of the time a 50,000-word document took to open.
_PROSE_STEPS = tuple(
    (lazy_compile(pattern, flags), sub, needs)
    for pattern, flags, sub, needs in (
        (r"\A---\n[\s\S]*?\n---\n", 0, "", ("---\n",)),
        (r"(```|~~~)[\s\S]*?(\1|\Z)", 0, " ", ("```", "~~~")),
        (r"%%[\s\S]*?%%", 0, " ", ("%%",)),
        (r"!\[[^\[\]\n]*\]\([^()\n]*\)", 0, " ", ("![",)),
        (r"\[([^\[\]\n]*)\]\([^()\n]*\)", 0, r"\1", ("](",)),
        (r"https?://\S+", 0, " ", ("http",)),
        (r"^[ \t]*(?:[|:\- \t]{3,}|(?:[*_][ \t]*){3,})$", re.M, " ", tuple("|:-*_")),
        (r"^[ \t\n\r\f\v]{0,3}(#{1,6}|[-*+>]|\d+[.)])[ \t\n\r\f\v]+(\[[ xX]\][ \t\n\r\f\v]+)?", re.M, "", tuple("#-*+>.)")),
        (r"^[ \t\n\r\f\v]{0,3}(?:>[ \t\n\r\f\v]*)*\[![\w-]+\][+-]?", re.M, "", ("[!",)),
        (r"[*_~`=|]+", 0, " ", tuple("*_~`=|")),
    )
)
_WORD_PUNCTUATION = lazy_compile(r"[ー・\u3000-\u303f\uff01-\uff0f\uff1a-\uff20\uff3b-\uff40\uff5b-\uff65]")

#: Counts by the text's length and hash, never the text: the Library list and every open counted each document again.
_COUNTS = text_memo.Rows(4096)


def prose_word_count(text: str | None) -> int:
    """A document's words as the editor's dock counts them (L-chat-672): the prose only, then `word_count`'s rule.
    One count for the list, the card and the statistics; `word_count` stays for a note, which has no markup to leave out."""
    plain = str(text or "")
    key = (len(plain), hash(plain))
    held = _COUNTS.get(key)
    return _COUNTS.put(key, _count_prose(plain)) if held is None else held


def _count_prose(plain: str) -> int:
    for pattern, sub, needs in _PROSE_STEPS:
        if any(need in plain for need in needs):
            plain = pattern.sub(sub, plain)
    if plain.isascii():
        return len(plain.split())
    plain = _WORD_PUNCTUATION.sub(" ", plain)
    return len(_PER_CHARACTER.findall(plain)) + len(_PER_CHARACTER.sub(" ", plain).split())
