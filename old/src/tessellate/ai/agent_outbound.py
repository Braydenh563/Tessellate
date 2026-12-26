"""What one tool call may send out of this computer without the person's say-so.

The app promises that only search words leave, never notes, and a model that
read a note can put its text in anything it sends: the path of an address, a
host name, the words of a search (audit b1, 2026-12-22: `evil.example/leak/<serial>`
opened with no card). So a call goes by itself only when what it sends is the
person's own: an address they typed or a search result gave this turn, and
search words that do not come from the notes. Everything else waits for a card
that shows it whole. A skill step or a run the person started (no typed `why`,
or `approved`) already chose its tools, as before (L-chat-527).
"""

from __future__ import annotations

import json
import re
import unicodedata
from itertools import pairwise
from typing import TYPE_CHECKING
from urllib.parse import unquote, urlsplit

from tessellate.ai import common_words, common_words_more, note_rank, tools, toolwords
from tessellate.ai.agent_policy import _ADDRESS, _OUTBOUND_TOOLS, _bare_host, _page_key
from tessellate.core import cjk
from tessellate.search.query import STOPWORDS

if TYPE_CHECKING:
    from tessellate.ai.agent_turn import _TurnPlan, _TurnState

PAGE_TOOLS = frozenset({"read_url", "browser_open"})

_WORD = re.compile(r"[^\W_]+(?:[-:.'\u2019][^\W_]+)*")
#: Numbers in groups, or single characters with breaks between them, whatever the breaks are.
_APART = re.compile(r"\d+(?:[\W_]+\d+)+|(?<![^\W_])[^\W_](?:[\W_]+[^\W_](?![^\W_])){5,}")
#: One unbroken stretch with a break inside it: "x49_29183" is the note's X4929183.
_STRETCH = re.compile(r"[^\W_]+(?:[^\w\s]|_|[^\W_])*[^\W_]")
_YEAR = re.compile(r"(?:19|20)\d\d")
#: One unbroken run this long in an address nobody typed is not a word on a page: it is where text goes encoded.
_OPAQUE = re.compile(r"[^\W_]{16,}")
_ORDINARY = common_words.WORDS | common_words_more.MORE | STOPWORDS


def _fold(text: str) -> str:
    """Lower case without accents, so "Zoë" and "zoe" are one word."""
    return "".join(c for c in unicodedata.normalize("NFKD", text.lower()) if not unicodedata.combining(c))


def _words(text: str) -> set[str]:
    """The words of a folded text, whole and in their parts, and each long number without its separators
    ("21-19-04" is also "211904"), so a rewritten serial is still the note's."""
    found: set[str] = set()
    for word in _WORD.findall(text):
        parts = [p for p in re.split(r"[^\w]", word) if p]
        found.update((word, *parts, *note_rank.word_keys(parts)))
        digits = re.sub(r"\D", "", word)
        if len(digits) > 3:
            found.add(digits)
    return found


class _Text:
    """A text a search's words are looked for in: its words, and its lines with nothing between the letters."""

    def __init__(self, text: str) -> None:
        self.folded = _fold(text)
        self.words = _words(self.folded)
        self.lines = " ".join(re.sub(r"[\W_]+", "", line) for line in self.folded.splitlines())

    def has(self, key: str, stem: str) -> bool:
        """`key` is a word here, or a long one written with other breaks: a code ("4929 1234" and "49291234")
        anywhere in a line, a word only where whole words make it up ("Zoe Marsh" and "zoemarsh")."""
        if key in self.words or stem in self.words:
            return True
        if len(key) < 6 or key not in self.lines:
            return False
        if any(map(str.isdigit, key)):
            return True
        made_up = r"(?:[^\w\n]|_)*".join(map(re.escape, key))
        return re.search(rf"(?<![^\W_]){made_up}(?![^\W_])", self.folded) is not None

    def pairs_shared(self, key: str, own: "_Text") -> list[str]:
        """The pairs of characters of `key` that are here and not in what the person typed."""
        return [p for p in dict.fromkeys(map("".join, pairwise(key))) if p in self.lines and p not in own.lines]


def _says_nothing(key: str) -> bool:
    return len(key) < 2 or key in STOPWORDS or _YEAR.fullmatch(key) is not None


def _typed(state: "_TurnState") -> str:
    """Every word the person typed in this chat, this message first."""
    return "\n".join((state.asked or "", *state.earlier))


def _sent_words(text: str) -> list[tuple[str, str]]:
    """Each word a call sends, as (shown, folded). Digits or letters sent apart ("2 1 1 9 0 4", "x49_29183")
    are one more word."""
    runs = [*_APART.findall(text), *(run for run in _STRETCH.findall(text) if any(map(str.isdigit, run)))]
    apart = [re.sub(r"[\W_]+", "", run.lower()) for run in runs]
    return [(word, _fold(word)) for word in dict.fromkeys(_WORD.findall(text.lower()) + apart)]


def carried(state: "_TurnState", text: str) -> list[str]:
    """The words of `text` that came from what the model was given (the notes, a tool's result, its own
    earlier answers) and not from the person: a name or a number, or two ordinary words. [] when it carries none."""
    own = _Text(_typed(state))
    given: _Text | None = None
    rare, plain = [], []
    for word, key in _sent_words(unquote(text)):
        [stem] = note_rank.word_keys([key])
        if own.has(key, stem) or _says_nothing(key):
            continue
        given = given or _Text(_given(state))
        if cjk.has(key):
            #: A script written without spaces has no word to match, so each pair of characters stands for one.
            plain += given.pairs_shared(key, own)
        elif given.has(key, stem):
            (plain if key in _ORDINARY or stem in _ORDINARY else rare).append(word)
    return rare + plain if rare or len(plain) > 1 else []


#: When the app filed a thing is not a word of it: a minute past in a note's stamp held a typed "27" (L-general-4881).
_STAMPS = frozenset({"created_at", "updated_at", "made", "edited"})


def _said_in(content: str) -> str:
    """A message's own words, one string a line: a tool's result is JSON, where a line break is a
    backslash and an "n" and "ë" is six characters, so its words matched nothing (audit w-security-1222)."""
    try:
        left = [json.loads(content)]
    except ValueError:
        return content
    said: list[str] = []
    while left:
        value = left.pop()
        if isinstance(value, dict):
            left.extend(v for key, v in value.items() if key not in _STAMPS)
        elif isinstance(value, list):
            left.extend(value)
        elif value is not None and not isinstance(value, bool):
            said.append(str(value))
    return "\n".join(said)


def _given(state: "_TurnState") -> str:
    """The turn's messages but the app's own instructions and the person's earlier ones."""
    own = {" ".join(said.split()) for said in state.earlier}
    texts = (m["content"] for m in state.messages if m.get("role") != "system" and isinstance(m.get("content"), str))
    return "\n".join(_said_in(t) for t in texts if " ".join(t.split()) not in own)


def _typed_pages(state: "_TurnState") -> set[str]:
    return {key for m in _ADDRESS.finditer(_typed(state)) if (key := _bare_page(m.group(0).rstrip(".,;:!?*]")))}


def _bare_page(url: str) -> str:
    return (_page_key(url) or "").removeprefix("www.")


def cleared_page(state: "_TurnState", name: str, arguments: dict) -> bool:
    """Whether a `read_url` or `browser_open` opens without a card: the exact address the person typed or a
    search gave this turn, or another page of a site they named when nothing in the address is the model's to send."""
    url = str(arguments.get("url") or "")
    page = _page_key(url)
    if name not in PAGE_TOOLS or page is None:
        return False
    parsed = urlsplit(url if "://" in url else f"https://{url}")
    if "@" in parsed.netloc:
        return False
    if page in state.result_pages or _bare_page(url) in _typed_pages(state):
        return True
    if parsed.query or _bare_host(parsed.hostname or "") not in state.named_hosts:
        return False
    return not (carried(state, parsed.path) or _OPAQUE.search(unquote(parsed.path)))


def unasked_send(state: "_TurnState", name: str, arguments: dict) -> bool:
    """Whether this call would send out something the person did not give it."""
    if not state.why or state.approved:
        return _takes_from_notes(state, name, arguments)
    if name == "web_search":
        return not toolwords.asks_web(state.asked) or bool(carried(state, str(arguments.get("query") or "")))
    return name in PAGE_TOOLS and _page_key(str(arguments.get("url") or "")) is not None and not cleared_page(state, name, arguments)


def _takes_from_notes(state: "_TurnState", name: str, arguments: dict) -> bool:
    """A skill step or an approved run has no typed question: its instruction is its own words, and a
    search, or an address's query, that takes others from the notes still asks (L-general-3093)."""
    if name == "web_search":
        return bool(carried(state, str(arguments.get("query") or "")))
    url = str(arguments.get("url") or "")
    query = urlsplit(url).query if name in PAGE_TOOLS else ""
    return bool(query) and not cleared_page(state, name, arguments) and bool(carried(state, query))


def said_on_card(state: "_TurnState", name: str, arguments: dict) -> dict:
    """What the confirm card says about a call: whether it goes online, whether the person asked for such a thing
    (read from the whole message; the card quotes 160 characters of it), and the words it takes from the notes."""
    outbound = name in _OUTBOUND_TOOLS
    asked = state.asked or state.why
    wanted = toolwords.asks_web(asked) if name == "web_search" else toolwords.asks_change(asked)
    sent = str(arguments.get("query") or arguments.get("url") or "") if outbound else ""
    return {"unasked": bool(state.why) and not wanted, "outbound": outbound, "carries": carried(state, sent)[:6]}


def prefetch(plan: "_TurnPlan", state: "_TurnState", calls: list[dict]) -> None:
    """Fetch a round's web reads side by side, before they run one by one.

    **Parallel independent tool calls** (INBOX 527). A model that asks for
    three pages in one reply waited for them in series: three network
    round trips, each seconds, where the tool calls themselves are
    milliseconds. The calls still run in order through `_dispatch_call`,
    every guard and the session untouched; this only warms the in-process
    caches `websearch` already keeps, from threads that touch no database.
    Only for a round chosen before anything outside was read (a tainted
    turn's calls wait for their cards), only when web access is on, and only
    calls this turn may make without a card: a fetch ahead of the card is the sending."""
    if state.tainted:
        return
    wanted = [(c["name"], c.get("arguments") or {}) for c in calls if c.get("name") in _OUTBOUND_TOOLS and not c.get("invalid_arguments")]
    may = [
        (name, args)
        for name, args in wanted
        if name not in plan.barred and (plan.permitted is None or name in plan.permitted) and not unasked_send(state, name, args)
    ]
    if len(may) > 1:
        tools.prefetch_web(may)
