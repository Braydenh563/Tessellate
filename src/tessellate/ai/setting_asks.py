"""Settings and capability asks by chat (L-chat-797 to 799): a sentence about the companion, the model or web
search is the app's to answer before any note is searched.

Two shapes, one phrase table each:

- `read_act` finds a setting to change ("hide the mascot", "make the companion bigger", "mute it", "set answer
  length to short") and returns the `set_setting` act `app_acts` plans: a card that waits for Confirm, with Undo.
  The companion's menu is the act table (`COMPANION`): each row has its phrasings, and "mascot", "character",
  "little guy", "buddy", "avatar" are all the companion.
- `events` answers what is only asked ("move it to the left", "which model are you using", "does anything leave my
  computer", "turn on web search") from what the app is now: a line and a button, never a note. Turning web
  search on stays the person's press on the Web button, which asks for consent (`toggleWebSearch`), so the answer
  carries a button that does exactly that.

Both read the whole sentence anchored, so a note search that merely mentions a companion is not caught
(`tests/test_setting_asks_l797.py` runs 20 phrasings of each row and the notes questions that must stay notes).
"""

from __future__ import annotations

import re

from tessellate.ai import capability
from tessellate.core.lazyre import lazy_compile

_LEAD = r"^(?:(?:please|pls|hey|ok|okay|now|so|can you|could you|would you|will you|i want you to|i'?d like you to|i want to|i'?d like to|let'?s|just)\s+)*"
_TAIL = r"(?:\s+(?:please|now|thanks|thank you|for me|right now|again|from my screen|on my screen|from the screen|from here|for now|away|from view))*\s*[.!]*$"
_ART = r"(?:the |my |that |this |your |our )?"
_WHO = (
    r"(?:(?:little |corner |desktop |tiny |cute |floating |on[- ]screen )*(?:companion|buddy|mascot|character|avatar|sprite|critter|creature)|atlas"
    r"|little (?:guy|fella|dude|friend)(?: in the (?:corner|bottom corner))?|(?:guy|fella|dude|figure|thing|friend) in the (?:corner|bottom corner))"
)
#: Without the bare name: "what is Atlas" can be a note called Project Atlas, so only a described character asks why it is there.
_WHO_DESCRIBED = _WHO.replace("|atlas", "", 1)
_T = rf"{_ART}{_WHO}"
_OFF = r"(?:hide|remove|dismiss|banish|disable|get rid of|turn off|switch off|shut off|take away|put away|stop showing|ditch|lose)"
_ON = r"(?:show|bring back|unhide|restore|enable|turn on|switch on|put back|summon|bring out|bring in|let me see|get back|return)"


def _c(body: str):  # noqa: ANN202
    return lazy_compile(f"{_LEAD}{body}{_TAIL}", re.I)


#: The companion's menu rows, as (setting, value, phrasings). "companion" is the existing on/off setting
#: (`app_acts.SETTINGS`); the others are the choices of `CHOICES`.
COMPANION: tuple[tuple[str, object, tuple], ...] = (
    ("companion", False, (_c(rf"{_OFF}\s+{_T}"), _c(rf"(?:turn|switch|shut)\s+{_T}\s+off"), _c(rf"i (?:do not|don'?t) (?:want|need|like) {_T}(?: (?:there|here|any ?more|on screen))?"))),
    ("companion", True, (_c(rf"{_ON}\s+{_T}"), _c(rf"(?:turn|switch)\s+{_T}\s+on"), _c(rf"(?:bring|put|get)\s+{_T}\s+back"), _c(rf"i want {_T} back"))),
    ("companion_size", "1.3", (_c(rf"(?:make|set|get|have)\s+{_T}\s+(?:a bit |a little |much |way |slightly )?(?:bigger|larger|big|large|huge)"), _c(rf"(?:enlarge|grow)\s+{_T}"), _c(rf"{_T}\s+(?:bigger|larger)"))),
    ("companion_size", "0.8", (_c(rf"(?:make|set|get|have)\s+{_T}\s+(?:a bit |a little |much |way |slightly )?(?:smaller|small|tiny|little)"), _c(rf"(?:shrink|downsize)\s+{_T}"), _c(rf"{_T}\s+smaller"))),
    ("companion_size", "1", (_c(rf"(?:make|set|put|reset)\s+{_T}\s+(?:back )?(?:to )?(?:its )?(?:normal|default|medium|regular) size"), _c(rf"reset (?:the )?size of {_T}"))),
    ("companion_actions", "calm", (
        _c(rf"(?:calm|calm down|settle)\s+{_T}(?:\s+down)?"),
        _c(rf"(?:make|keep|get)\s+{_T}\s+(?:calm(?:er)?|less (?:active|busy|lively))"),
        _c(rf"{_T}\s+(?:is|keeps)\s+(?:too|so)\s+(?:busy|lively)"),
    )),
    ("companion_actions", "off", (
        _c(rf"(?:mute|silence|quieten|shush|hush)\s+{_T}"),
        _c(rf"(?:stop|quit)\s+{_T}\s+(?:from )?(?:talking|speaking|chattering|fidgeting|waving|moving|animating|jumping|bouncing|doing (?:things|stuff|tricks))"),
        _c(rf"(?:make|keep|get)\s+{_T}\s+(?:stop (?:talking|waving|moving)|quiet(?:er)?|still|less chatty)"),
        _c(rf"{_T}\s+(?:is|keeps)\s+(?:too|so)\s+(?:chatty|noisy|distracting|annoying)"),
    )),
    ("companion_actions", "normal", (_c(rf"unmute\s+{_T}"), _c(rf"(?:make|let)\s+{_T}\s+(?:livelier|more (?:active|lively|chatty|animated))"), _c(rf"let\s+{_T}\s+(?:talk|move|wave|play|roam) again"))),
    ("companion_who", "me", (_c(rf"(?:change|switch|set|make|swap|turn)\s+{_T}\s+(?:in)?to\s+(?:be )?(?:my (?:own )?(?:avatar|face|look)|me)"), _c(r"use (?:my (?:own )?(?:avatar|face)|me) as (?:the |my )?(?:corner )?(?:companion|buddy|mascot)"))),
    ("companion_who", "atlas", (_c(rf"(?:change|switch|set|make|swap|turn)\s+{_T}\s+(?:in)?to\s+(?:be )?atlas"), _c(r"use atlas as (?:the |my )?(?:corner )?(?:companion|buddy|mascot)"))),
    ("companion_who", "persona", (_c(rf"(?:change|switch|set|make|swap|turn)\s+{_T}\s+(?:in)?to\s+(?:be )?(?:the )?(?:chat'?s )?persona"),)),
    ("companion_follow", "on", (_c(rf"(?:make|let|have)\s+{_T}\s+follow\s+(?:my |the )?(?:mouse|cursor|pointer)(?: around)?"), _c(r"(?:turn on|enable) (?:faces )?follow(?:ing)? (?:my |the )?(?:mouse|cursor|pointer)"))),
    ("companion_follow", "off", (_c(rf"(?:stop|don'?t let|make)\s+{_T}\s+(?:stop )?(?:from )?follow(?:ing)?\s+(?:my |the )?(?:mouse|cursor|pointer)"),)),
)

_WEB = r"(?:web ?search|internet search|online search|searching the web|the web|internet access)"
#: Settings Chat can change that have a card: where each is kept, the values and what a card says. `page` values
#: are the browser's (`chatOpenActTarget.setting`), `server` ones are preferences.
CHOICES: dict[str, dict] = {
    "companion_size": {"store": "page", "key": "avatar-buddy-size", "default": "1", "label": {"1.3": "Make the corner companion larger", "0.8": "Make the corner companion smaller", "1": "Put the corner companion back to its normal size"}},
    "companion_actions": {"store": "page", "key": "avatar-buddy-actions", "default": "calm", "label": {"calm": "Make the corner companion calm (it rests until something happens)", "off": "Keep the corner companion still (it only blinks and looks)", "normal": "Let the corner companion be lively again"}},
    "companion_who": {"store": "page", "key": "avatar-buddy", "default": "persona", "label": {"me": "Use your avatar as the corner companion", "atlas": "Use Atlas as the corner companion", "persona": "Use the chat's persona as the corner companion"}},
    "companion_follow": {"store": "page", "key": "avatar-follow", "default": "off", "label": {"on": "Make faces follow the pointer (eyes and heads turn towards your mouse)", "off": "Stop faces following the pointer"}},
    "answer_length": {"store": "server", "key": "response_mode", "default": "normal", "label": {"quick": "Set how long answers are to Short", "normal": "Set how long answers are to Normal", "detailed": "Set how long answers are to Detailed"}},
    "web_search": {"store": "server", "key": "web_search_enabled", "default": False, "label": {False: "Turn off web search"}},
}
_LENGTH = lazy_compile(
    rf"{_LEAD}(?:set|change|switch|put|make)\s+(?:the |my )?(?:answer|reply|response)s?(?: length| size)?\s+(?:to|as|be)\s+(?P<v>short|quick|brief|normal|default|standard|detailed|long|full)(?:\s+answers?)?{_TAIL}", re.I)
_LENGTH_VALUE = {"short": "quick", "quick": "quick", "brief": "quick", "normal": "normal", "default": "normal", "standard": "normal", "detailed": "detailed", "long": "detailed", "full": "detailed"}
_WEB_OFF = _c(rf"(?:turn off|switch off|disable|stop using|deactivate)\s+(?:the |my )?{_WEB}")
_WEB_OFF2 = _c(rf"(?:turn|switch)\s+(?:the |my )?{_WEB}\s+off")


def read_act(text: str) -> dict | None:
    """The `set_setting` act a sentence is, or None. `value` is a bool for the companion's on/off and the choice's
    value otherwise (`CHOICES`)."""
    said = " ".join((text or "").split())
    if len(said) > 90 or re.search(r"\b(?:desktop|tray)\b", said, re.I):
        return None  # the desktop companion has its own setting (`app_acts`)
    for setting, value, patterns in COMPANION:
        if any(p.match(said) for p in patterns):
            return {"intent": "set_setting", "setting": setting, "value": value}
    if (found := _LENGTH.match(said)):
        return {"intent": "set_setting", "setting": "answer_length", "value": _LENGTH_VALUE[found.group("v").lower()]}
    if _WEB_OFF.match(said) or _WEB_OFF2.match(said):
        return {"intent": "set_setting", "setting": "web_search", "value": False}
    return None


def plan(parsed: dict, c: dict, say) -> dict:  # noqa: ANN001
    """The card for a `CHOICES` setting: `say` is `app_acts._say` (the line, the card that waits for Confirm)."""
    from tessellate.core import deps

    meta = CHOICES[parsed["setting"]]
    value = parsed["value"]
    previous = deps.get_config().get_preference(meta["key"], meta["default"]) if meta["store"] == "server" else meta["default"]
    step = {"name": "set_setting", "arguments": {"store": meta["store"], "key": meta["key"], "value": value, "previous": previous}}
    return say(c, meta["label"][value], [step])


def known() -> set[tuple[str, str]]:
    """The (store, key) pairs `app_acts` may write besides its own."""
    return {(m["store"], m["key"]) for m in CHOICES.values()}


# --- what is only asked ----------------------------------------------------------------------------------


def _s(body: str):  # noqa: ANN202
    return lazy_compile(f"{_LEAD}{body}{_TAIL}", re.I)


_SPOT = r"(?:to |over to |into |onto |in |at )?(?:the |my )?(?:left|right|top|bottom|corner|middle|centre|center|other side|side|another (?:spot|place|corner)|somewhere (?:else|different)|a different (?:spot|place|corner)|(?:top|bottom)[- ](?:left|right))(?: (?:side|corner|of (?:the|my) (?:screen|page)))?(?: of (?:the|my) (?:screen|page))?"
_ACTION = r"(?:wave|dance|jump|say (?:hi|hello)|do a (?:trick|dance|flip)|sit|sleep|nap|play|spin|bow|sing|come here|roll over|smile|speak|talk|blink|wink|run|walk|fly)"
_BEHAVE = (
    _s(rf"(?:move|put|place|drag|relocate|slide|shift|send|position|park)\s+{_T}\s*{_SPOT}"),
    _s(rf"where (?:is|did|has|'s)\s+{_T}(?: (?:go|gone|went))?"),
    _s(rf"(?:make|get|have|let|tell|ask)\s+{_T}\s+{_ACTION}(?:\s+(?:for me|a bit|again))?"),
    _s(rf"(?:can|could|will) (?:you|{_T})\s+(?:make\s+)?{_T}?\s*{_ACTION}"),
    _s(rf"(?:say (?:hi|hello) to|wave (?:at|to)|talk to|pet|poke|feed)\s+{_T}"),
)
_WHY = (
    _s(rf"(?:why|what|who)(?: is|'s| are| was)?\s+(?:there\s+)?(?:a |an |that |this |the |my |some )?(?:{_WHO_DESCRIBED}|(?:little )?(?:character|figure(?! number)|creature|face|thing|guy)(?: [a-z ]{{0,24}})?(?: (?:in|on|at|over) (?:the |my )?(?:corner|screen|page|bottom|app)[a-z ]{{0,16}})?)(?: (?:for|doing|there|here|on my [a-z]+|in the [a-z ]+))*"),
    _s(rf"(?:what(?:'s| is)|who(?:'s| is)) (?:the )?(?:{_WHO_DESCRIBED}) (?:for|about|doing)"),
    _s(rf"what does\s+{_T}\s+do"),
)
_MODEL_NAME = r"(?:model|llm|language model|ai model|chat model)"
_NOW = r"(?: (?:right now|now|at the moment|just now))?"
_MODEL = (
    _s(rf"(?:which|what) (?:ai |chat |language |local )?{_MODEL_NAME}(?: are you| are you using| is (?:this|that|it|answering|running|being used|connected|loaded|on|in use)| do you (?:use|run)| am i (?:talking|speaking|chatting) (?:to|with))"),
    _s(r"(?:which|what) (?:is|'s) (?:answering|writing|replying|talking|running|behind (?:this|you|the answers))(?: (?:to )?me)?"),
    _s(rf"(?:are|do) you (?:using|running|on|a|an|got) (?:an? |any )?(?:ai |local |chat |language )?{_MODEL_NAME}"),
    _s(rf"do you have (?:a |an |any )?(?:ai |local |chat |language )?(?:{_MODEL_NAME}|brain)(?: connected| running| on| set up)?"),
    _s(rf"(?:is|are) (?:there |there a |a |an |any )(?:an? |any )?(?:ai |chat |local |language )?(?:{_MODEL_NAME}|llm)(?: (?:connected|running|on|set up|available|loaded|installed|working))?{_NOW}"),
    _s(rf"(?:is|are) (?:the |my |a )?(?:local )?(?:{_MODEL_NAME}|ollama|ai)(?: server)? (?:up|running|on|off|connected|working|loaded|installed|started|available){_NOW}"),
    _s(r"(?:is|are) ollama(?: up| running| on| connected| working| installed| started)?"),
    #: Never a bare "it", "that" or "this": "who wrote it" after a note about a book asks about the book, and identity ("am i talking to a bot") is small talk about the persona (L-chat-800).
    _s(r"who (?:wrote|made|composed|generated|said|is writing) (?:the answer|that answer|this answer|these answers)"),
    _s(rf"(?:did|was|is) (?:a |an |the )?(?:{_MODEL_NAME}|ai) (?:write|make|compose|generate|used|answering|behind)(?: (?:that|this|it|the answer|that answer))?"),
    _s(rf"why (?:is|are) (?:the |my |your )?(?:{_MODEL_NAME}|ollama|ai)(?: server)? (?:off|down|not (?:on|running|connected|working|loaded)|disconnected|offline|missing|unavailable)"),
    _s(rf"am i (?:talking|speaking|chatting) (?:to|with) (?:a |an )?{_MODEL_NAME}(?: or [a-z ]{{2,24}})?"),
)
_MODEL_VERBS = r"(?:connect|set up|setup|install|add|get|download|pull|enable|use|start|launch|switch|change|choose|pick|select|run|try|find|load)"
_MODEL_THE = r"(?:an? |the |my |another |some |one |any )?(?:different |bigger |better |local |small(?:er)? |new |chat |language |ai )*"
_CONNECT = (
    _s(rf"(?:how (?:do|can|could|would) i |i (?:want|need|would like) to |i'?d like to |help me |show me how to |how to )?{_MODEL_VERBS}\s+(?:to |with )?{_MODEL_THE}(?:{_MODEL_NAME}|ollama)(?: server| connection)?(?: here| now| in atlas| for chat| to chat)?"),
    _s(rf"(?:open|show|go to|take me to|bring up|pull up|show me|where (?:are|is))\s+(?:the |my )?(?:models?|ollama|llm|{_MODEL_NAME})(?: settings| page| panel| tab| options| manager)?"),
    _s(r"(?:open|show|show me|go to|take me to|bring up|pull up)\s+(?:the |my )?(?:ai|chat|llm|ollama) settings"),
)
_PRIVACY = (
    _s(r"(?:does|will|do|is|are|can) (?:anything|any data|any of (?:my|this|it)|my (?:notes|data|stuff)|everything|something)(?: i (?:write|type|say|save))?(?: ever)? (?:leave|get sent|go anywhere|go online|get uploaded|get shared|stay (?:on|in|local|private)|go to (?:the )?(?:cloud|internet|server))(?: [a-z ]{0,30})?"),
    _s(r"(?:is|are) (?:this|that|my (?:notes|data)|everything|it|atlas|tessellate|the app|this app) (?:really |actually |truly )?(?:private|safe|secure|local|offline|confidential|stored locally)(?: [a-z ]{0,24})?"),
    _s(r"do you (?:go online|connect to the internet|send (?:my |any |the )?(?:notes|data|anything)(?: [a-z ]{0,20})?|upload(?: [a-z ]{0,20})?|share(?: [a-z ]{0,20})?|phone home|track me|spy on me|use the internet|use the cloud)"),
    _s(r"(?:are you|is this) (?:online|offline|local|connected to the internet|in the cloud|sending [a-z ]{2,30})"),
    _s(r"where (?:is|are) my (?:notes|data) (?:stored|kept|saved|going)"),
    _s(r"(?:is|are|does|will) (?:my |any |all )?(?:notes|data|stuff)(?: i (?:write|type|save))? (?:sent|go(?:ing)?|uploaded|shared|synced|backed up) (?:anywhere|to (?:the )?(?:cloud|internet|server|servers|anyone|openai|google))"),
)
_WEB_ON = (
    _s(rf"(?:how (?:do|can) i |i (?:want|need) to |i'?d like to |help me )?(?:turn on|switch on|enable|activate|allow|start|use|flip on|set up|connect)\s+(?:the |my |a )?{_WEB}"),
    _s(rf"(?:turn|switch)\s+(?:the |my )?{_WEB}\s+on"),
    _s(r"(?:allow|let) (?:you|atlas) (?:to )?(?:search|use|browse) (?:the )?(?:web|internet)"),
    _s(r"(?:can|could|will|do) you (?:search|use|browse|go on) (?:the )?(?:web|internet|online)"),
    _s(rf"is {_WEB}(?: on| off| enabled| available| working)"),
)
_PANEL = (_s(r"(?:open|show|bring up|pull up|go to|take me to)\s+(?:the |my )?(?:web|internet|browser) (?:panel|search panel|pane|results|search)"), _s(r"(?:open|show) (?:the )?web"))
_ONLINE_ASK = (
    _s(r"(?:google|bing|duckduckgo|ddg|search google for|search online for|look up online|look online for|search the (?:web|internet|net) for)\s+.{2,80}"),
    _s(r"search (?:the )?(?:web|internet|net|online)(?: for .{2,80})?"),
    _s(r"(?:what'?s|whats|what is|tell me|show me|give me|any|got any)\s+(?:the |today'?s |some )?(?:latest |top |current |breaking |today'?s |world |local )*news(?: today| now| right now| headlines| please)?"),
    _s(r"(?:the )?(?:latest |today'?s |top )?(?:news|headlines)(?: today| now)?"),
    _s(r"(?:look (?:it|that|this) up|check|find (?:it|that|this)|search (?:for )?(?:it|that|this))(?: (?:on|in))? (?:the )?(?:web|internet|online|google)"),
)
_COMPANION_LINES = {
    "move": "Drag it where you like and it keeps that place. Right-click it for Stay here on every page, Tuck behind the bar, and Call back and reset its place.",
    "act": "I cannot make it act on command, but you can: click it to say hello, or right-click it for its menu (say hello, size, how lively it is, where it stays).",
    "why": "That is the corner companion, Atlas by default: a small character that reacts as you use the app. It never touches your notes. Say hide the companion and I turn it off, or right-click it for its menu.",
}
_PRIVATE = (
    "Your notes stay on this computer. Nothing is sent anywhere on its own. Only two things can reach out, and only when you switch them on: "
    "web search sends just your search words to the engine you choose, and an outside model provider, if you connect one, sees what you send it. "
)


def _hit(patterns, said: str) -> bool:  # noqa: ANN001
    return any(p.match(said) for p in patterns)


def _open(surface: str, label: str) -> dict:
    return {"kind": "open", "surface": surface, "label": label}


def _reply(text: str, offer: dict | None = None, asks: list[str] | None = None) -> list[dict]:
    #: The offer's button is drawn on the answer's last paragraph when that line is its label (`digestOffer`).
    events: list[dict] = [{"type": "answer", "delta": f"{text}\n\n{offer['label']}" if offer else text}]
    if offer:
        events.append({"type": "offer", "offer": offer})
    if asks:
        events.append({"type": "offer", "offer": {"kind": "ask", "label": "", "asks": asks}})
    return events


def _chosen_events(connected: bool, name: str) -> list[dict]:
    """The same question where the person picked the composer (L-chat-3651): what is connected, and what answers."""
    there = f"{name} is connected and is not asked" if connected else "No model is asked"
    return _reply(f"The composer is chosen here, so these answers are put together from your notes. {there}. Pick a model in the Model menu to have it answer.")


def _saved_name(config) -> str:  # noqa: ANN001
    return (str(config.get_preference("chat_model", "") or "") if config else "") or "your chat model"


def _model_events(said: str, running: bool, name: str) -> list[dict]:
    who = bool(re.search(r"\bwho (?:wrote|made|composed|generated|said|is writing)|\b(?:did|was|is) (?:a|an|the) (?!.*\b(?:running|connected|on|up|loaded|available|installed|started|working)\b)", said, re.I))
    ollama = bool(re.search(r"\bollama\b", said, re.I))
    if running:
        text = f"A model is connected: {name}. It writes the open-ended answers, and your notes are looked up and quoted by the app itself. Change it in Settings, Models."
        if who:
            text = f"It depends on the answer: lookups in your notes are composed by the app from your own words, and open-ended answers are written by {name}."
    else:
        text = "No model is connected, so these answers are composed from your notes. Connect one in Settings, Models."
        if ollama:
            text = "Ollama is not running here, so no model is connected and these answers are composed from your notes. Connect one in Settings, Models."
        elif _hit(_CONNECT, said) and not _hit(_MODEL, said):
            text = "Connect a model in Settings, Models. No model is connected now, so these answers are composed from your notes."  # a how-to leads with the how
        elif who:
            text = "I composed it from your notes: with no model connected, answers quote what you wrote. Connect one in Settings, Models to have it write more freely."
    if re.match(r"(?:please )?(?:open|show|go to|take me to|bring up|pull up)\b", said.lower()):
        text = "Opening Settings, Models. " + text
    return _reply(text, _open("settings:models", "Open Settings, Models"))


def _web_on(config) -> bool:  # noqa: ANN001
    return bool(config and config.get_preference("web_search_enabled", False))


def names_one(question: str) -> bool:
    """Whether the sentence asks about the model, privacy or the web search here: the app's own to answer, whatever a note says."""
    said = " ".join((question or "").split())
    return len(said) <= 120 and (_hit(_PRIVACY, said) or _hit(_MODEL, said.rstrip("? ")) or _hit(_CONNECT, said) or _hit(_WEB_ON, said))


def events(question: str, config, running: bool, *, name: str = "", chosen: bool = False, connected: bool = False) -> list[dict] | None:
    """The reply events for a settings or capability question, or None when the sentence is not one. `running` is
    whether a model answers now; `config` holds the preferences; `name` is the model this surface answers with.
    `chosen`: the composer was picked over a model, and `connected` says whether there is one to pick."""
    said = " ".join((question or "").split())
    if not said or len(said) > 120:
        return None
    low = said.lower()
    if _hit(_BEHAVE, said):
        return _reply(_COMPANION_LINES["act" if re.search(_ACTION, low) else "move"])
    if _hit(_WHY, said):
        return _reply(_COMPANION_LINES["why"], asks=["Hide the companion"])
    if _hit(_PRIVACY, said) and not capability.safe_doing(said):
        state = "Web search is on right now." if _web_on(config) else "Web search is off right now."
        return _reply(_PRIVATE + state, _open("settings:websearch", "Open Settings, Web search"))
    if _hit(_MODEL, said.rstrip("? ")) or _hit(_CONNECT, said):  # the pattern ends at a full stop: "which model are you using?" was a note search
        return _chosen_events(connected, name) if chosen else _model_events(said.rstrip("? "), running, name or _saved_name(config))
    return _web_events(said, config)


def _web_events(said: str, config) -> list[dict] | None:  # noqa: ANN001
    """The web panel and web search asks, from the live preference."""
    if _hit(_PANEL, said):
        line = "Opening the web panel." + ("" if _web_on(config) else " Web search is off, so it will not search until you turn it on.")
        return _reply(line, _open("web-panel", "Open the web panel"))
    if _hit(_WEB_ON, said) or (not _web_on(config) and _hit(_ONLINE_ASK, said)):
        if _web_on(config):
            return _reply("Web search is already on. Only your search words leave this computer, never your notes.", _open("web-panel", "Open the web panel"))
        return _reply(
            "Web search is off, so I only read what is on this computer. Turning it on sends just your search words to the search engine you choose, never your notes.",
            _open("web-search-on", "Turn on web search"),
        )
    return None
