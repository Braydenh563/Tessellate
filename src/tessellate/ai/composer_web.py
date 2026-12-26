"""What the app says about a pasted link, and about the web being unavailable.

The 22-10 bug doc, three rows:

- "Read <url> and tell me about it" searched the notes for "read", "www" and
  "thesaurus" and answered with unrelated notes. A link is a page to read: with
  web access on it is fetched and summarised (`page_analysis`); with it off the
  reply says what is needed and where the switch is.
- A failing web search (SearXNG not running) was a dead end. The reply names the
  service, says what it could not do, and links the setting that fixes it.
- Reading a page that refuses the reader says so, with the reason it gave.

Every sentence about a page is the page's own; the rest is wording about what
the app can do.
"""

from __future__ import annotations

import logging
import re
from urllib.parse import urlparse

from tessellate.ai import page_analysis
from tessellate.ai.toolwords import OPENS_ADDRESS, WEB_ADDRESS
from tessellate.core import names

_URL = re.compile(WEB_ADDRESS, re.I)
_TRAIL = ".,;:!?)]}>'\"”’"
_KEEP = re.compile(r"\b(?:save|add|bookmark|clip|remember|store|file|append|link|attach|tag|put|pin)\b", re.I)
_READ = re.compile(
    r"\b(?:read|summari[sz]e|summary|tl;?dr|tell me|what(?:'s| is| does)|explain|analy[sz]e|check|look at|open|about|says?|gist|key points|overview|review|digest)\b", re.I
)

SETTINGS_LABEL = "Open web search settings"


def url_in(question: str) -> str | None:
    """The first web address in `question`, with its scheme, or None."""
    m = _URL.search(question or "")
    if not m:
        return None
    url = m.group(0).rstrip(_TRAIL)
    if url.lower().startswith("www."):
        url = "https://" + url
    return url if urlparse(url).hostname else None


def reads_link(question: str) -> bool:
    """Whether the link in `question` is to be read: asked about, or alone.
    "Save <url> to my notes" is not (that is a note to write)."""
    url_match = _URL.search(question or "")
    if not url_match:
        return False
    if opens_link(question):
        return True
    rest = (question[: url_match.start()] + " " + question[url_match.end():]).strip(" .,;:!?()")
    if _KEEP.search(rest):
        return False
    return bool(_READ.search(rest))


def opens_link(question: str) -> bool:
    """The message is a link to open and nothing about the notes: alone, or after "open" or "go to"."""
    text = (question or "").strip()
    return not _KEEP.search(text) and bool(OPENS_ADDRESS.search(text) or (url_in(text) and len(text.split()) == 1))


def _host(url: str) -> str:
    return (urlparse(url).hostname or url).removeprefix("www.")


def web_off(url: str, setting_on: bool = False) -> dict:
    """The reply to a link while web access is off: what is needed, where it is. With the setting on it is the
    box that reads notes only, and "turn on web search" sent the person to a switch already on (L-general-720)."""
    if setting_on:
        return {"text": f"I can read {_host(url)} and tell you what it says, but not from here: this answers from your notes only. Send the link in Chat with Agent mode on.", "offer": None}
    return {
        "text": (
            f"I can read {_host(url)} and tell you what it says, but web access is off, and with it off I only read what is on this computer. "
            "Turn on web search in Settings, then send the link again.\n\n" + SETTINGS_LABEL
        ),
        "offer": {"kind": "open", "surface": "settings:websearch", "label": SETTINGS_LABEL},
    }


def unreadable(url: str, reason: str) -> dict:
    return {
        "text": f"I could not read {_host(url)}: {reason.rstrip('.')}. You can open it yourself from the link, or try another page.\n\n{url}",
        "offer": None,
    }


#: The one line that starts the search service by hand. Only the Guide's web
#: search topic shows it (a reply gives buttons, INBOX 1490), and a test keeps
#: the two in step.
DOCKER_ONE_LINER = "docker run -d --name searxng -p 8888:8080 -v searxng:/etc/searxng searxng/searxng"
START_LABEL = "Start SearXNG"
SETUP_LABEL = "Set it up in Settings"
PANEL_LABEL = "Open the web panel"
#: The token is the button's, so it follows the switch; the reply's own words hold the plain name (`line`), which is
#: what a saved chat, a copy, an export and the model's history read.
PROVIDER_LABEL = "{name:otherSearch}"
#: The chip under a search that could not run (L217): it sends this text, and the chat reads it as the earlier question asked of the notes alone (`chat_extra.notes_instead`).
NOTES_INSTEAD = "Search my notes instead"


def down_buttons(*, can_start: bool) -> dict:
    """The buttons under a web search that was asked for and could not run
    (INBOX 1490: "not a pasted docker command"): start the service when the
    app can, set it up, open the web panel, or pick another provider. The first
    is the offer; the rest are its `also`, one line each."""
    setup = {"kind": "open", "surface": "settings:websearch", "label": SETUP_LABEL}
    rest = [{"kind": "open", "surface": "web-panel", "label": PANEL_LABEL}, {"kind": "open", "surface": "settings:websearch", "label": PROVIDER_LABEL, "line": names.plain(PROVIDER_LABEL)}, {"kind": "ask", "label": "", "asks": [NOTES_INSTEAD]}]
    if can_start:
        return {"kind": "searxng-start", "label": START_LABEL, "also": [setup, *rest]}
    return {**setup, "also": rest}


def can_start(url: str, provider: str) -> bool:
    """Whether the app can launch the search service itself: the provider may
    be SearXNG and the address is empty or this computer's own."""
    from tessellate.search import searxng_manager

    host = (urlparse(url if "//" in url else f"//{url}").hostname or "") if url else ""
    return provider != "duckduckgo" and host in ("", "127.0.0.1", "localhost", "::1") and searxng_manager.source_available()


def can_start_here() -> bool:
    """`can_start` for the address and provider Settings holds now."""
    from tessellate.core import deps
    from tessellate.search import websearch

    try:
        return can_start(*websearch.settings_from(deps.get_config()))
    except Exception:  # noqa: BLE001  # an unreadable setting is no address
        logging.getLogger(__name__).debug("can_start_here: an unreadable setting is no address", exc_info=True)
        return False


def start_reply(*, can_start: bool) -> dict:
    """"Start it" after a search that could not run: the buttons, not a pasted
    command (INBOX 1490); the words say which of them can do it from here."""
    offer = down_buttons(can_start=can_start)
    head = (
        "SearXNG is not running. The first button starts it from here."
        if can_start
        else names.plain("SearXNG does not start from this app. Set it up in Settings, or {name:otherSearch|low}.")
    )
    return {"text": f"{head}\n\n{_button_lines(offer)}", "offer": offer}


def _button_lines(offer: dict) -> str:
    return "\n\n".join(one.get("line") or one["label"] for one in [offer, *offer["also"]] if one["label"])


def search_down(reason: str, searxng_url: str, provider: str, *, can_start: bool = False) -> dict:
    """A web search that could not run, in plain words with the buttons that
    fix it (`down_buttons`).

    With SearXNG chosen and no address saved it is not "down": it was never set
    up, and the reply says so rather than naming a service that does not exist."""
    offer = down_buttons(can_start=can_start)
    if provider == "searxng" and not searxng_url:
        head = (
            "Web search is not set up yet: SearXNG is chosen as the search service, but no search service address is saved. "
            "Your notes did not hold an answer either."
        )
    else:
        where = f" at {searxng_url}" if searxng_url else ""
        head = f"I tried to search the web, but the search service{where} is not answering ({reason.rstrip('.')}). Your notes did not hold an answer either."
    return {"text": f"{head}\n\n{_button_lines(offer)}", "offer": offer}


def page_summary(page: dict, url: str) -> dict:
    """A fetched page told back: its name and size, its key points, key terms
    and sections, every point a sentence of the page."""
    found = page_analysis.analyse(page.get("blocks") or [])
    title = page_analysis._plain(str(page.get("title") or _host(url)))
    size = []
    if page.get("words"):
        size.append(f"{int(page['words']):,} words")
    if page.get("read_minutes"):
        size.append(f"{page['read_minutes']} min read")
    lines = [f"**{title}** ({', '.join([_host(url)] + size)})"]
    if found["key_points"]:
        lines += ["", "The main points:"] + [f"- {p}" for p in found["key_points"]]
    else:
        text = page_analysis._plain(str(page.get("text") or ""))[:400]
        lines += ["", text or "I could not find readable text on that page."]
    if found["terms"]:
        lines += ["", "Key terms: " + ", ".join(found["terms"]) + "."]
    heads = [s["title"] for s in found["sections"] if s["level"] > 1][:8] or [s["title"] for s in found["sections"]][:8]
    if len(heads) > 1:
        lines += ["", "Sections: " + "; ".join(heads) + "."]
    return {"text": "\n".join(lines), "offer": None}
