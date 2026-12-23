"""The screensaver by a sentence (L-general-3386): "start the screensaver", "turn it off", "make it wait ten minutes".

Its settings are this device's (screensaver-control.js), so nothing is written here. A start and its settings page
are places to go (`navigate`); a change is a `set_setting` step holding a patch of the record, on a card that waits
for Confirm. The AI's own `set_setting` reads its value with the same words (`asked`). The page checks the patch again.
"""

from __future__ import annotations

import json
import re
from datetime import datetime

from tessellate.ai import recognise as rec
from tessellate.core import paths
from tessellate.core.lazyre import lazy_compile

def _listed() -> list[dict]:
    """The scenes, from the page's own list of them (frontend/js/screensaver-list.js, JSON between its brackets)."""
    try:
        text = (paths.bundle_root() / "frontend" / "js" / "screensaver-list.js").read_text(encoding="utf-8")
        return json.loads(text[text.index("= [") + 2:text.rindex("]") + 1])
    except (OSError, ValueError):
        return []  # no page beside this server: the sentences that name a scene go unread, the rest still work


SCENES = {scene["id"]: scene for scene in _listed()}
#: The record's choices a sentence can name, as the page holds them (`CHOICES` in screensaver-control.js).
CHOICES = {
    "scene": tuple(SCENES), "saverScene": tuple(name for name, scene in SCENES.items() if scene["group"] == "saver"),
    "where": ("lock", "open"), "hour": ("auto", "passing", "dawn", "day", "dusk", "night"),
    "who": ("current", "atlas", "me", "none"), "colours": ("look", "theme", "night"), "moves": ("calm", "usual", "lively"),
}
_SWITCHES = ("on", "time", "logo", "lock", "saver", "shuffle")
WAIT = range(1, 61)
_MINUTES = {"wait": WAIT, "dim": range(0, 61), "each": range(0, 121)}
WAIT_LINE = f"The screensaver can wait {WAIT[0]} to {WAIT[-1]} minutes."

_LEAD = r"^(?:(?:please|pls|hey|ok|okay|now|so|and|then|can you|could you|would you|i want you to|i want to|i'?d like to|let'?s|just)\s+)*"
_TAIL = r"(?:\s+(?:please|now|thanks|thank you|for me|right now))*$"
_IT = r"(?:the |my |a |this )?(?:screen ?-?saver|lock[- ]?screen (?:picture|scene))"
#: A length of time as `_words` leaves it: "ten minutes" is "~10".
_WAIT = r"~(?P<n>\d+)"
_CALLED = {name: rf"(?:just )?(?:the |my |a |an )?{scene['words']}" for name, scene in SCENES.items()} or {"none": r"(?!)"}
_SCENE = "|".join(f"(?P<{name}>{words})" for name, words in _CALLED.items())
_ANY = "|".join(_CALLED.values())


def _c(body: str):  # noqa: ANN202
    return lazy_compile(f"{_LEAD}(?:{body}){_TAIL}", re.I)


_OPENS = _c(
    rf"(?:(?:open|show(?: me)?|go to|take me to|change|edit|customi[sz]e|adjust|set up|configure|manage|choose|pick)\s+)?{_IT}(?:'s)? (?:settings|options|preferences|setup)"
    rf"|(?:change|edit|customi[sz]e|adjust|set up|configure|manage|choose|pick)\s+{_IT}"
    rf"|(?:what(?:'s| is| are)|see|view|check|tell me)\s+{_IT}(?:'s)? (?:settings|options|preferences|set to|set up as)")
#: "Put it on" and "turn it on now" are asking to see it; "turn it on" alone is the switch.
_STARTS = _c(
    rf"(?:start|run|begin|launch|play|show(?: me)?|open)\s+{_IT}|put (?:on )?{_IT}(?: on| up)?")
_NOW = _c(rf"{_IT} (?:right )?(?:now|please)|(?:(?:turn|switch) on {_IT}|(?:turn|switch) {_IT} on) (?:right )?now")
_START = {"intent": "navigate", "surface": "screensaver", "line": "Starting the screensaver. Any key, press or touch ends it."}
#: One of them by name, for once: "start the lake screensaver", "show me the screensaver with the lake".
_STARTS_ONE = (
    _c(rf"(?:start|run|begin|launch|play|show(?: me)?|open|put on)\s+(?:{_SCENE}) (?:scene )?(?:screen ?-?saver|as (?:a|the) screen ?-?saver)"),
    _c(rf"(?:start|run|begin|launch|play|show(?: me)?|open|put on)\s+{_IT} (?:with|on|as|showing) (?:{_SCENE})(?: scene)?"),
)
#: What a sentence changes, in the order they are tried: (the patch, its phrasings). Named in full, with the screensaver in it.
_CHANGES: tuple[tuple[dict, tuple], ...] = (
    ({"on": False}, (
        _c(rf"(?:turn off|switch off|disable|deactivate|get rid of|remove|stop using)\s+{_IT}"), _c(rf"(?:turn|switch)\s+{_IT}\s+off"),
        _c(rf"(?:stop|don'?t let|never let)\s+{_IT}\s+(?:from )?(?:start(?:ing)?|com(?:e|ing) on|show(?:ing)?)(?: up| by itself| on its own)?"),
        _c(rf"(?:i (?:don'?t|do not) (?:want|need|like)|no more)\s+{_IT}(?: any ?more)?"))),
    ({"on": True}, (_c(rf"(?:turn on|switch on|enable|activate|bring back|turn back on)\s+{_IT}"), _c(rf"(?:turn|switch|bring|put)\s+{_IT}\s+(?:back on|on|back)"))),
    ({"reset": True}, (
        _c(rf"(?:reset|restore)\s+{_IT}(?:'s)?(?: settings)?(?: (?:back )?to (?:its |the )?(?:defaults?|usual|normal)(?: settings)?)?"),
        _c(rf"(?:put|set|change|turn)\s+{_IT}(?:'s)?(?: settings)? (?:back )?to (?:its |the )?(?:defaults?|usual|normal)(?: settings)?"))),
    ({"time": False}, (_c(rf"(?:hide|remove|turn off|don'?t show)\s+the (?:time|clock) (?:on|from|in|during) {_IT}"),)),
    ({"time": True}, (_c(rf"(?:show|put|turn on|add)\s+the time (?:on|to|in|during) {_IT}"),)),
    ({"logo": False}, (_c(rf"(?:hide|remove|turn off|don'?t show|take)\s+the (?:app |tessellate )?logo (?:off |on|from|in|during)\s*{_IT}"),)),
    ({"logo": True}, (_c(rf"(?:show|put|turn on|add)\s+the (?:app |tessellate )?logo (?:on|to|in|during) {_IT}"),)),
    ({"shuffle": False}, (_c(rf"(?:stop|don'?t) (?:shuffl(?:e|ing)|chang(?:e|ing)) {_IT}(?:s|'s scenes?| scenes?)?"), _c(rf"(?:turn|switch) off {_IT} shuffle"))),
    ({"shuffle": True}, (_c(rf"(?:shuffle|mix up|rotate) {_IT}(?:s|'s scenes?| scenes?)?"), _c(rf"(?:use|show|have) a (?:different|new|random) {_IT} (?:each|every) time"), _c(rf"(?:turn|switch) on {_IT} shuffle"))),
    ({"saver": False}, (_c(rf"(?:don'?t|do not|never|stop) (?:use|using) (?:a|the) battery ?savers? (?:as|for) {_IT}(?: on battery)?"),)),
    ({"saver": True}, (_c(rf"use (?:a|the) battery ?saver (?:as|for) {_IT}(?: (?:when )?on battery)?"),)),
    ({"where": "open"}, (_c(rf"(?:start|show|run|use|let)\s+{_IT}\s+(?:start |run |show )?(?:also )?(?:while|when) (?:the app|tessellate|it) is (?:also )?(?:open|idle|open and idle)(?: too| as well)?"),)),
    ({"where": "lock"}, (_c(rf"(?:only )?(?:start|show|run|use)\s+{_IT}\s+(?:only )?(?:on|over) the lock ?screen(?: only)?"),)),
    ({"lock": False}, (_c(rf"(?:don'?t|do not|never|stop) lock(?:ing)?(?: the app| tessellate)? (?:when|as) {_IT} (?:starts|comes on|runs)"),)),
    ({"lock": True}, (_c(rf"lock(?: the app| tessellate)? (?:when|as) {_IT} (?:starts|comes on|runs)"),)),
)
_WAITS = (
    _c(rf"(?:make|have|let|get)\s+{_IT}\s+(?:to )?(?:wait|start after|come on after)(?: for)? {_WAIT}"),
    _c(rf"(?:(?:start|show|run|turn on|set)\s+)?{_IT}\s+(?:to )?(?:(?:start|come on|begin|wait) )?(?:(?:after|for|in|to|at)\s+)?{_WAIT}(?: idle)?"),
    _c(rf"(?:wait|leave it|give it)(?: for)? {_WAIT} (?:before|until|till) (?:starting |you start |showing )?{_IT}(?: starts| comes on)?"),
    _c(rf"(?:set|change|make|put)\s+{_IT}(?:'s)? (?:wait|delay|time(?:out|r)?)\s+(?:to|as) {_WAIT}"),
)
#: Another scene as it runs; "every hour" is one of the two lengths `_words` leaves as they are.
_EACH = _c(
    rf"(?:(?:make|have|let|get)\s+{_IT}(?:s|'s scenes?| scenes?)?\s+(?:to )?(?:change|rotate|shuffle|switch)(?: scenes?)?|(?:change|rotate|shuffle|switch|alternate|mix up)\s+{_IT}(?:s|'s scenes?| scenes?)?)"
    rf" (?:every|each|after every) (?:{_WAIT}|(?P<one>minute|hour))")
_SCENE_ASKS = (
    _c(rf"(?:set|change|switch|make|turn|have)\s+{_IT}(?:'s)?(?: scene| picture)?\s+(?:(?:in)?to |show |be |as )?(?:be |show )?(?:{_SCENE})(?: scene)?"),
    _c(rf"(?:use|show|put|set|have|i want)\s+(?:{_SCENE})(?: scene)? (?:as|on|for|in) {_IT}"),
    _c(rf"(?:use|set|have|i want|choose|pick|switch to|change to)\s+(?:{_SCENE}) (?:scene )?screen ?-?saver"),
)


#: 1 to 60 said as words; no more is a wait it takes. (`recognise` reads "twenty five minutes" as five.)
_ONES = "one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split()
_TENS = {"twenty": 20, "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60}
_COUNT = lazy_compile(rf"\b(?:(?P<tens>{'|'.join(_TENS)})(?:[ -](?P<unit>{'|'.join(_ONES[:9])}))?|(?P<one>{'|'.join(sorted(_ONES, key=len, reverse=True))}))\b", re.I)


def _digits(found: re.Match) -> str:
    tens, unit = found.group("tens"), found.group("unit") or found.group("one")
    return str((_TENS[tens.lower()] if tens else 0) + (_ONES.index(unit.lower()) + 1 if unit else 0))


def _words(text: str) -> str:
    """`text` with its lengths of time in minutes, as the one reader (`recognise`) has them: "wait an hour" is "wait ~60"."""
    said = _COUNT.sub(_digits, " ".join(str(text or "").split()).rstrip(" .!"))
    if len(said) > 100:
        return said
    now = datetime(2026, 1, 1, 9)
    #: What each kind of span keeps round its number: "in ten minutes" is a moment, "10 minutes before" a warning ahead.
    for span in reversed(rec.recognise(said, now=now)):
        if span.kind == "alert":
            said = f"{said[:span.start]}~{span.value} before{said[span.end:]}"
        elif span.kind in ("datetime", "duration"):
            length = span.value - now if span.kind == "datetime" else span.value
            said = f"{said[:span.start]}{'in ' * (span.kind == 'datetime')}~{int(length.total_seconds() // 60)}{said[span.end:]}"
    return said


def _patch(said: str) -> dict | None:
    """The change a sentence that names the screensaver asks for: {"wait": 0} and up is checked by the caller."""
    for patch, patterns in _CHANGES:
        if any(p.match(said) for p in patterns):
            return dict(patch)
    if found := next((m for p in _WAITS if (m := p.match(said))), None):
        return {"wait": int(found.group("n"))}
    if found := _EACH.match(said):
        return {"shuffle": True, "each": int(found.group("n") or {"minute": 1, "hour": 60}[found.group("one").lower()])}
    if found := next((m for p in _SCENE_ASKS if (m := p.match(said))), None):
        return {"scene": _named(found)}
    return None


def _named(found: re.Match) -> str:
    return next(name for name in _CALLED if found.group(name))


def _start(scene: str) -> dict:
    """A start of the scene that is chosen, or of one named for this time only."""
    if not scene:
        return dict(_START)
    return {**_START, "scene": scene, "line": f"Starting the screensaver: {SCENES[scene]['name']}. Any key, press or touch ends it."}


def at_once(text: str) -> dict | None:
    """A start that only its "now" or "please" makes one: "turn the screensaver on now", "screensaver please"."""
    return dict(_START) if _NOW.match(" ".join(text.split()).rstrip(" .!?")) else None


def read(text: str) -> dict | None:
    """The act `text` is: a start or the settings page (`navigate`), a change (`set_setting`), or None."""
    said = _words(text)
    if len(said) > 100 or not re.search(r"saver|lock[- ]?screen (?:picture|scene)", said, re.I):
        return None
    if _STARTS.match(said):
        return dict(_START)
    if found := next((m for p in _STARTS_ONE if (m := p.match(said))), None):
        return _start(_named(found))
    if (patch := _patch(said)) is not None:
        return {"intent": "set_setting", "setting": "screensaver", "value": patch}
    if _OPENS.match(said):
        return {"intent": "navigate", "surface": "reveal:set-screensaver", "line": "Opening the screensaver in Settings, Account & security."}
    return None


#: What can be said right after a sentence about it, with "it" or nothing in its place: (the words, the whole sentence).
_NEXT = (
    (_c(rf"(?:(?:make|have|let) it )?(?:wait|start after|come on after|after)(?: for)? {_WAIT}(?: instead)?"), "make the screensaver wait ~{n}"),
    (_c(r"(?:turn|switch) it (?:back )?(?P<n>on|off)(?: again)?"), "turn the screensaver {n}"),
    (_c(rf"(?:make|change|set|switch) it (?:to |be )?(?P<n>{_ANY})(?: instead)?"), "set the screensaver to {n}"),
    (_c(r"(?P<n>(?:hide|show) the (?:time|logo))(?: on it)?"), "{n} on the screensaver"),
    (_c(r"(?P<n>start) it(?: again)?"), "start the screensaver"),
)


def follow(text: str, before: str) -> str | None:
    """The whole sentence a short one stands for when the one before it was about the screensaver."""
    if read(before) is None:
        return None
    said = _words(text)
    for pattern, whole in _NEXT:
        if found := pattern.match(said):
            return whole.format(**{k: v for k, v in found.groupdict().items() if k == "n"})
    return None


def asked(value: object) -> dict | None:
    """What the AI's tool asks for by a value alone ("off", "10 minutes", "clock", "start"), or None."""
    said = _words(str(value if value is not None else "")).lower()
    if said in ("start", "start now", "now", "run", "show"):
        return {"start": True}
    whole = {"on": "turn on the screensaver", "off": "turn off the screensaver", "true": "turn on the screensaver", "false": "turn off the screensaver",
             "reset": "reset the screensaver", "default": "reset the screensaver", "defaults": "reset the screensaver"}.get(said)
    tries = [whole] if whole else [said, f"set the screensaver to ~{said}" if said.isdigit() else f"set the screensaver to {said}", follow(said, "start the screensaver") or ""]
    return next((patch for one in tries if one and (patch := _patch(one)) and fits(patch)), None)


def fits(patch: object) -> bool:
    """Whether `patch` is one the record can take."""
    def one(key: str, value: object) -> bool:
        if key in _MINUTES:
            return type(value) is int and value in _MINUTES[key]
        if key == "mix":  # the ones the shuffle is ticked for, a space between
            return isinstance(value, str) and all(name in SCENES for name in value.split())
        return isinstance(value, bool) if key in _SWITCHES else value in CHOICES.get(key, ())

    if patch == {"reset": True}:
        return patch["reset"] is True
    return isinstance(patch, dict) and bool(patch) and all(one(k, v) for k, v in patch.items())


def label(patch: dict, past: bool = False) -> str:
    """The change in one line: what a card asks, or what the tool did (`past`)."""
    if set(patch) == {"shuffle", "each"} and patch["shuffle"] and patch["each"]:
        said = "minute" if patch["each"] == 1 else f"{patch['each']} minutes"
        return f"The screensaver changes scene every {said}" if past else f"Change the screensaver's scene every {said}"
    if len(patch) > 1:  # the whole record, which is Undo of a reset
        return "The screensaver is set as it was" if past else "Set the screensaver as it was"
    (key, value), = patch.items()
    if key == "start":
        return "Started the screensaver"
    if key == "wait":
        said = f"{value} minute{'' if value == 1 else 's'}"
        return f"The screensaver now starts after {said}" if past else f"Start the screensaver after {said}"
    if key == "scene":
        return f"The screensaver now shows {SCENES[value]['name']}" if past else f"Show {SCENES[value]['name']} as the screensaver"
    asks = {
        ("reset", True): ("Put the screensaver back to its defaults", "The screensaver is back to its defaults"),
        ("on", True): ("Turn on the screensaver", "The screensaver is on"), ("on", False): ("Turn off the screensaver", "The screensaver is off"),
        ("time", True): ("Show the time on the screensaver", "The screensaver shows the time"),
        ("time", False): ("Hide the time on the screensaver", "The screensaver hides the time"),
        ("logo", True): ("Show the logo on the screensaver", "The screensaver shows the logo"),
        ("logo", False): ("Hide the logo on the screensaver", "The screensaver hides the logo"),
        ("shuffle", True): ("Show a different screensaver each time", "The screensaver is a different one each time"),
        ("shuffle", False): ("Keep to one screensaver", "The screensaver keeps to one scene"),
        ("saver", True): ("Use a battery saver as the screensaver when on battery", "On battery, the screensaver is a battery saver"),
        ("saver", False): ("Keep the chosen screensaver when on battery", "On battery, the screensaver stays the one you chose"),
        ("where", "open"): ("Start the screensaver while the app is open and idle too", "The screensaver starts while the app is open and idle too"),
        ("where", "lock"): ("Start the screensaver on the lock screen only", "The screensaver starts on the lock screen only"),
        ("lock", True): ("Lock the app when the screensaver starts", "The app locks when the screensaver starts"),
        ("lock", False): ("Leave the app unlocked when the screensaver starts", "The app stays unlocked when the screensaver starts"),
    }
    return asks[key, value][past]


def takes() -> str:
    """What the AI's own tool may ask for, as its refusal says it."""
    names = ", ".join(scene["name"].lower() for scene in SCENES.values())
    return f"Screensaver is start, on, off, a scene ({names}) or a wait of {WAIT[0]} to {WAIT[-1]} minutes."


def plan(parsed: dict, c: dict, say) -> dict:  # noqa: ANN001
    """The card for a change; what it was is the page's to fill in (`applyThemeSteps`), so Undo has it."""
    patch = parsed["value"]
    if not fits(patch):
        return {"line": f"{WAIT_LINE} Say it again with a number in between."}
    card = say(c, label(patch), [{"name": "set_setting", "arguments": {"store": "page", "key": "screensaver", "value": patch, "previous": {}}}])
    if patch.get("on"):  # "turn on the screensaver" can mean see it now, which is the other sentence
        card["line"] += " To see it now, say: start the screensaver."
    return card
