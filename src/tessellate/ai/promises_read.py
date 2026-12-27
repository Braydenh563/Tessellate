"""What a note says somebody owes somebody: one sentence in, promises out, with no model.

"I told Lena I'd send her two case studies" is a task with a person on the other end, and it is almost never
written as a tick box. This module reads the plain sentences people do write, both ways round:

- **mine**, what the person owes: "I'll get back to Priya with an estimate", "I promised Tom the figures",
  "I owe Mum a call", "Borrowed Dan's drill", "Dan needs the drill back by Saturday";
- **theirs**, what is owed to them: "Priya to share the list", "She'll send dates", "Still waiting on Tom for the
  budget", "Tom hasn't replied about the invoice", "Lent Marcus the lamp".

and the sentences that end one: "Sent Priya the scope", "Tom approved the invoice", "Got the dates from Lena".

Three rules keep it quiet. **A doubt, a condition and a question put to somebody are nobody's word**
(`ai/promises_doubt.py`): "I doubt Tom sent it", "if he asks", "ask Lena if Tom sent it". **A promise has a person on the other end**: "I need to write the copy" is a task, and
Tasks has it. **Only verbs that hand something over count** after "will" (`_GIVE`), so "Marcus will be forty" says
nothing. What a promise means across notes (the same one again, settled, gone quiet) is `ai/promises.py`'s.
"""

from __future__ import annotations

import hashlib
import re
from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass, field, replace
from datetime import date, datetime

from tessellate.ai import common_words, promises_dated, promises_deeds, promises_doubt, promises_guess, recognise, tag_stem
from tessellate.core import text_memo
from tessellate.core.calendar_words import WEEKDAYS_LOWER
from tessellate.core.lazyre import LazyPattern, lazy_compile
from tessellate.core.note_marks import FENCE
from tessellate.core.sentence_end import NOT_ABBREVIATED
from tessellate.entry import properties, task_lines

MINE = "mine"
THEIRS = "theirs"

_SPACES = re.compile(r"\s+")

#: One sentence is read up to here: every pattern below is bounded by it.
_MAX_SENTENCE = 320
_MAX_WHAT = 110

#: People who go by what they are. "the landlord", "my sister", and Mum and Dad with no article at all.
_ROLES = (
    "landlord|landlady|plumber|electrician|builder|decorator|gardener|cleaner|garage|mechanic|dentist|doctor|gp|surgery|"
    "vet|nurse|school|nursery|teacher|tutor|lecturer|supervisor|professor|bank|accountant|solicitor|lawyer|agent|agency|"
    "letting agent|estate agent|council|insurers?|insurance|boss|manager|client|team|recruiter|editor|publisher|designer|"
    "developer|neighbours?|neighbors?|brother|sister|son|daughter|wife|husband|partner|girlfriend|boyfriend|flatmate|"
    "housemate|roommate|cousin|aunt|uncle|gran|nan|grandma|grandad|parents|kids|children|twins|in-laws|family|tenants?|"
    "students|class|committee|office|hairdresser|optician|pharmacy|library|hospital|clinic|printers|mum|mom|dad|coach|vendor|supplier|courier"
)
#: Capitalised words that are never somebody's second name: "buy Rowan Christmas crackers".
#: The weekdays are the one list (`core/calendar_words.py`).
_DAYS = "|".join(WEEKDAYS_LOWER)
_NOT_SECOND = f"I|Christmas|Xmas|Easter|Halloween|New|{_DAYS}"
_NAME = rf"[A-Z][a-zà-öø-ÿ]+(?:[-'’][A-Z][a-zà-öø-ÿ]+)?(?: (?!(?:{_NOT_SECOND})\b)[A-Z][a-zà-öø-ÿ]+(?:[-'’][A-Z][a-zà-öø-ÿ]+)?)?"
#: Somebody who is somebody else's: "Rowan's teacher". Only people, so "Rowan's school bag" stays a thing.
_KIN = (
    "teacher|tutor|coach|boss|doctor|nurse|mum|mom|dad|gran|nan|grandma|grandad|parents|partner|girlfriend|boyfriend|"
    "wife|husband|sister|brother|son|daughter|flatmate|housemate|neighbour|neighbor|carer|childminder"
)
#: "Mom" is read as family or as a name, never both: with two ways to read each, thirty in a row were a billion (L-general-3834).
_PLAIN = r"(?!(?:Mum|Mom|Dad)\b(?![-'’ ][A-Z]))"
_ONE = rf"(?:{_NAME}['’]s (?:{_KIN})\b|(?:[Tt]he|[Mm]y|[Oo]ur) (?:{_ROLES})|[Mm]um|[Mm]om|[Dd]ad|{_PLAIN}{_NAME})"
#: One person, or several said together: "Nell, Rowan and Sam", "mum & dad". `names_in` takes them apart.
_WHO = rf"{_ONE}(?:(?:,\s*(?:and\s+|&\s*)?|\s+(?:and|&)\s+){_ONE}){{0,30}}"
_ANYBODY = re.compile(_WHO)
_BETWEEN = re.compile(r",\s*(?:and\s+|&\s*)?|\s+(?:and|&)\s+")
_PRONOUN = r"(?:he|she|they|He|She|They)"
_THEM = r"(?:him|her|them)"
_SUBJECT = rf"(?P<who>{_WHO}|{_PRONOUN})"
_OBJECT = rf"(?P<who>{_WHO}|{_THEM})"

#: What a person hands over when they say they will. Anything else after "will" is news about them.
_GIVE = (
    "pick me up|pick us up|drop me off|drop us off|send|share|give|bring|get back|come back|get|confirm|check|reply|respond|answer|call|ring|phone|text|email|message|"
    "introduce|book|review|approve|sign off|sign|write|draft|pay|return|let|look into|look at|look over|find out|find|fix|"
    "test|order|pick up|drop off|drop|forward|arrange|organise|organize|sort out|sort|update|show|help|lend|post|print|"
    "prepare|finish|deliver|make|cook|collect|chase|ask|tell|remind|invite|invoice|refund|transfer|buy|read|proofread|"
    "speak to|talk to|put together|follow up|set up|circulate|upload|add|cover|take|move|cancel|schedule|provide|supply|"
    "submit|file|repair|replace|measure|quote|estimate|decide"
)
_DO = rf"(?P<verb>{_GIVE})\b"
_SOON = r"(?:(?:also|probably|definitely|then|now|still|just|finally|try to|try and|have to|need to) )?"

_WILL = (
    r"(?:'ll|’ll| will| is going to| are going to| has to| have to| needs to| need to| promised to| agreed to|"
    r" offered to|['’]s going to| is about to| (?:is|are) coming(?: over| round| back)? to| is meant to| are meant to| is supposed to| are supposed to| was going to| were going to|"
    r"(?: has| have)? (?:said|says) (?:that )?(?:he|she|they)(?:'d|’d|'ll|’ll| would| will| can| could)|"
    r" (?:he|she|they)(?:'d|’d|'ll|’ll))"
)
_I_WILL = (
    r"(?:I(?:'ll|’ll| will|'m going to|’m going to| am going to| need to| have to| must|'ve got to|’ve got to| promised to|"
    r" agreed to| offered to| said (?:that )?I(?:'d|’d|'ll|’ll| would| will))|"
    r"(?:Need to|Must|[Ll]et me|Will|[Ss]till (?:need|have) to|(?:I )?[Ff]orgot to|(?:I )?(?:[Mm]ust|[Nn]eed to|[Hh]ave to) remember to|Have to|Remember to|Don't forget to|Don’t forget to|Said I'd|Said I’d|Promised to|Agreed to|Offered to))"
)
_I_TOLD = (
    rf"(?:I(?:'ve|’ve| have)? )?(?:told|promised|assured|Told|Promised|Assured|[Ss]aid to|[Aa]greed with) {_OBJECT} (?:that )?"
    r"I(?:'d|’d|'ll|’ll| would| will)"
)


#: What was said out loud to somebody: any verb is a promise after it, not only the ones that hand something over.
_I_SAID = (
    r"(?:(?:I )?(?:[Pp]romised|[Aa]greed|[Oo]ffered) to|(?:I )?[Ss]aid (?:that )?I(?:'d|’d|'ll|’ll| would| will))"
)
#: Finding something out for somebody: "check with the landlord and tell Ana" is owed to Ana.
_ASKS = r"(?P<verb>ask|check|find out|look into|look at|look up|work out|speak to|speak with|talk to|chase up|chase|call|ring|phone)"
_AND_TELLS = r"(?:tell|(?:get|come|report) back to|update|let(?= .{2,30} know\b))"
_ON_ITS_WAY = {
    "sending": "send", "bringing": "bring", "sharing": "share", "coming back": "come back", "getting back": "get back", "dropping off": "drop off",
    "dropping": "drop", "delivering": "deliver", "posting": "post", "lending": "lend", "paying": "pay", "booking": "book", "arranging": "arrange",
    "organising": "organise", "organizing": "organize", "sorting out": "sort out", "sorting": "sort", "fixing": "fix", "forwarding": "forward",
    "ordering": "order", "returning": "return", "giving": "give", "picking up": "pick up", "writing": "write",
    "ringing back": "ring back", "calling back": "call back", "phoning back": "phone back",
}
_HAVE = r"(?:have got|got|have|Got|Have|Found|found)"
_MUST = r"(?:must|Must|need to|Need to|have to|Have to|should|Should|to|To|remember to|Remember to|gotta)"
#: The past of giving, which ends a promise, and the past of things arriving.
_GAVE = (
    "sent|shared|gave|given|returned|brought|confirmed|replied|responded|answered|called|rang|phoned|texted|emailed|messaged|"
    "introduced|booked|reviewed|approved|signed|wrote|written|drafted|paid|fixed|tested|ordered|picked up|dropped off|"
    "dropped|forwarded|arranged|organised|organized|sorted|updated|showed|finished|delivered|made|collected|told|refunded|"
    "transferred|bought|posted|printed|spoke to|spoke with|got back|came back|came through|handed over|handed|uploaded|"
    "submitted|repaired|replaced|provided|circulated|settled|cancelled|scheduled|read|checked|done|decided|agreed|quoted|"
    "helped|set up|put together"
)


#: Every pattern here that is compiled on its first use, for `make_ready`.
_LAZY: list[LazyPattern] = []


def _rx(pattern: str) -> LazyPattern:
    """Compiled on first use, or by `make_ready`: these fifty were 240 ms of the import the first page waits behind."""
    made = lazy_compile(pattern)
    _LAZY.append(made)
    return made


def make_ready(rest: Callable[[], None]) -> None:
    """Compile every pattern now, with a pause between them for a page that asks (`api/app.py` `_warm_code`)."""
    for pattern in _LAZY:
        pattern.compiled()
        rest()


#: The sentences that make a promise: (side, pattern, how the thing reads). The first that fits is the reading, so
#: the exact ones come first. `verb` and `rest` make the thing. A pattern that looks for somebody anywhere in the sentence
#: is slow, so it ends with letters it cannot do without: most sentences have somebody in them and none of those.
_RULES: tuple[tuple[str, ...], ...] = (
    (MINE, _rx(rf"^{_I_TOLD} {_SOON}{_DO}(?P<rest>.*)"), ""),
    (MINE, _rx(rf"^{_I_TOLD} {_SOON}(?P<verb>[a-z]+)\b(?P<rest>.*)"), "spoken"),
    (MINE, _rx(rf"^(?:I(?:'ve|’ve| have)? )?[Pp]romised {_OBJECT} (?P<rest>(?!to\b|that\b|I\b).+)"), "send"),
    (MINE, _rx(rf"^(?:I(?:'ve|’ve| have)? )?[Pp]romised (?P<rest>.+?) to {_OBJECT}\b"), "send"),
    (MINE, _rx(rf"(?:^(?:I )?|, I |\band I )(?:still )?(?:[Oo]we|[Ss]till owe) {_OBJECT} (?P<rest>.+)"), "owe", "we "),
    (MINE, _rx(rf"^(?:I(?:'ve|’ve| have)? )?[Bb]orrowed (?P<who>{_WHO})['’]s? (?P<rest>.+)"), "give back"),
    (MINE, _rx(rf"^(?:I(?:'ve|’ve| have)? )?[Bb]orrowed (?P<rest>.+?) (?:from|off) {_OBJECT}\b"), "give back"),
    (MINE, _rx(rf"^(?:I(?:'ve|’ve| have)? )?[Ss]till (?:got|have) (?P<who>{_WHO})['’]s? (?P<rest>[^,.;]+)"), "give back"),
    (MINE, _rx(rf"^(?:I(?:'ve|’ve)? )?{_HAVE} (?P<who>{_WHO})['’]s? (?P<rest>[^,.;]+?)(?:,|;| and| but)+ (?:I )?{_MUST} (?:return|give|take|bring|get)\b"), "give back"),
    (MINE, _rx(rf"\b{_SUBJECT} (?:needs|need|wants|want|would like) (?:his|her|their|the|my|that) (?P<rest>[^,.;]+?) back\b(?P<tail>.*)"), "give back", " back"),
    (MINE, _rx(rf"\b{_SUBJECT} (?:(?:has|have) )?(?:asked|needs|need|wants|want) me to {_DO}(?P<rest>.*)"), "", " me to "),
    (MINE, _rx(rf"\b{_SUBJECT} (?:(?:has|have) )?asked me for (?P<rest>.+)"), "send", "asked me for "),
    (MINE, _rx(rf"\b{_SUBJECT}(?: is| are|'s|’s) (?:still )?waiting (?:for|on) (?P<rest>my .+|.+? from me\b)"), "send", "waiting "),
    (MINE, _rx(rf"^(?:I )?(?:still )?(?:[Hh]ave|[Ss]till have|[Hh]ad)(?:n't|n’t| not) (?:yet |even )?(?P<verb>{_GAVE})\b(?P<rest>.*)"), "mine-not-yet"),
    (THEIRS, _rx(rf"^(?:I )?(?:{_I_WILL} )?[Cc]hase (?:up )?(?P<rest>(?!up\b|with\b|{_WHO}).+?) (?:from|with) {_OBJECT}\b"), "send"),
    (MINE, _rx(rf"^(?:\w+ )?{_I_WILL} {_SOON}{_ASKS}\b(?P<rest>[^.;]*?),? and (?:then )?{_AND_TELLS} {_OBJECT}(?=$|[\s.,;])"), "and-tell"),
    (MINE, _rx(rf"^(?:\w+ )?{_I_WILL} {_SOON}{_DO}(?P<rest>.*)"), "find-who"),
    (MINE, _rx(rf"^(?:\w+ )?{_I_SAID} {_SOON}(?P<verb>[a-z]+)\b(?P<rest>.*)"), "whose"),
    (THEIRS, _rx(rf"\b{_SUBJECT} (?:(?:has|have) )?promised (?:me|us) (?P<rest>.+)"), "send", "promised "),
    (THEIRS, _rx(rf"\b{_SUBJECT} (?:still )?(?:owes|owe) (?:me|us) (?P<rest>.+)"), "owe", " owe"),
    (THEIRS, _rx(rf"^(?:I(?:'ve|’ve| have)? )?[Ll]ent (?P<rest>.+?) to {_OBJECT}\b"), "give back"),
    (THEIRS, _rx(rf"^(?:I(?:'ve|’ve| have)? )?[Ll]ent {_OBJECT} (?P<rest>.+)"), "give back"),
    (THEIRS, _rx(rf"\b{_SUBJECT} (?:(?:has|have) )?borrowed (?:my|our) (?P<rest>.+)"), "give back", "borrowed "),
    (THEIRS, _rx(rf"\b[Ww]aiting (?:on|for) {_OBJECT} to (?P<verb>[a-z]+(?: back| up| off| out)?)\b(?P<rest>.*)"), "", "aiting "),
    (THEIRS, _rx(rf"\b[Ww]aiting (?:on|for) (?P<who>{_WHO})['’]s (?P<rest>.+)"), "send", "aiting "),
    (THEIRS, _rx(rf"\b[Ww]aiting (?:on|for) {_OBJECT}(?: (?:for|about|with|on) (?P<rest>.+))?(?=$|[.,;])"), "waiting", "aiting "),
    (THEIRS, _rx(rf"\b[Ww]aiting (?:on|for) (?P<rest>.+?) (?:from|off) {_OBJECT}\b"), "send", "aiting "),
    (THEIRS, _rx(rf"\b[Ww]aiting to hear (?:back )?from {_OBJECT}(?: (?:about|on) (?P<rest>.+))?"), "reply", "aiting "),
    (
        THEIRS,
        _rx(
            r"^(?:I(?:'ve|’ve| have)? )?(?:[Ss]till )?(?:[Nn]o (?:word|reply|response|answer|news)|(?:[Hh]eard )?[Nn]othing|[Rr]adio silence|"
            r"(?:[Nn]ot|[Nn]ever|(?:[Hh]ave|[Hh]ad)(?:n't|n’t| not)) heard(?: anything| a thing)?)(?: yet| back| at all)*"
            rf" from {_OBJECT}(?: yet| still| back| so far| at all)*(?:,? (?:about|on|re|regarding) (?P<rest>.+)|\W*$)"
        ),
        "silence",
    ),
    (THEIRS, _rx(rf"\b{_SUBJECT} (?:still |just )?(?:has|have|had|did)(?:n't|n’t| not) (?:yet |even )?(?P<verb>[a-z]+(?: back| off)?)\b(?P<rest>.*)"), "not-yet", "t "),
    (THEIRS, _rx(rf"^(?:Need to |Must )?[Cc]hase {_OBJECT}(?: (?:for|about|on|re|up) (?P<rest>.+))?"), "reply"),
    (THEIRS, _rx(rf"^(?:I(?:'ve|’ve| have)? )?[Aa]sked {_OBJECT} for (?P<rest>.+)"), "send"),
    (THEIRS, _rx(rf"^(?:I(?:'ve|’ve| have)? )?[Aa]sked {_OBJECT} to {_DO}(?P<rest>.*)"), ""),
    (THEIRS, _rx(rf"\b{_SUBJECT}{_WILL} {_SOON}{_DO}(?P<rest>.*)"), "will"),
    (THEIRS, _rx(rf"\b{_SUBJECT}(?: is| are|'s|’s|'re|’re| will be|'ll be|’ll be) (?:just |also |now )?(?P<verb>{'|'.join(_ON_ITS_WAY)})\b(?! (?:was|were|is|are)\b)(?P<rest>.*)"), "will", "ing"),
    (THEIRS, _rx(rf"^(?P<who>{_WHO}) to {_DO}(?P<rest>.*)"), ""),
)
#: The same, with whether it can only be at the start: `match` there does not try every other place first.
_MAKES = tuple((side, pattern, how, "".join(cue), pattern.pattern.startswith("^")) for side, pattern, how, *cue in _RULES)
#: On a list line any verb is an action: "Tom to rethink the footer".
_LISTED = _rx(rf"^(?P<who>{_WHO})(?: to|:) (?P<verb>[a-z]+)\b(?P<rest>.*)")
#: A list line that opens on the verb is mine: "Email Tom about the invoice".
_LISTED_MINE = re.compile(rf"^(?P<verb>{_GIVE})\b(?P<rest>.*)", re.IGNORECASE)

#: Who the thing is for, inside the words after the verb: "Priya the scope", "the launch email for Priya".
_DIRECT = _rx(rf"^\s*(?:back )?(?:to |with |on )?{_OBJECT}(?=$|[\s.,;'’])")
_FOR_ONESELF = frozenset("read buy get make cook order take find".split())
_TOLD = re.compile(r"\b(?:told|asked|reminded|assured|promised) $")
_WHOSE = _rx(rf"(?P<who>{_WHO})['’]s\b")
_HANDED_TO = _rx(rf"\b(?:to|for) {_OBJECT}(?=$|[\s.,;'’])")
_INDIRECT = _rx(rf"\b(?:to|for|with|from|about) {_OBJECT}(?=$|[\s.,;])(?!\s+[A-Z])")

#: Any other deed the person opens a sentence on: "Watered Jonah's plants".
_ANY_DEED = r"(?!Need|Indeed|Speed|Red\b|Bed\b)[A-Z][a-z]+ed|Fed|Took|Built|Kept|Drove|Taught"
_I_GAVE = _rx(rf"^(?:And |Then |Also |Finally |Just |Now )?(?:(?:I|We)(?:'ve|’ve| have)? )?(?:just |finally |now |also |already )?(?P<verb>{_GAVE}|{_GAVE.title()})\b(?P<rest>.*)")
_I_DID = _rx(rf"^(?P<verb>{_ANY_DEED})\b(?P<rest>.*)")
_AND_DID = _rx(rf"(?:\band|, then)(?: I)?(?: then| also)? (?P<verb>{_GAVE})\b(?P<rest>.*?)(?=\band (?:{_GAVE})\b|$)")
_HEARD = _rx(rf"\b[Hh]eard (?:back )?from {_OBJECT}(?: (?:about|on|re) (?P<rest>.+))?")
_THEY_GAVE = _rx(rf"\b{_SUBJECT}(?: has| have|'s|’s|'ve|’ve)? (?:just |finally |now |also |already )?(?P<verb>{_GAVE})\b(?P<rest>.*)")
_GOT = _rx(rf"\b(?:[Gg]ot|[Rr]eceived|[Hh]ave|[Hh]ad)\b (?P<rest>.+?) (?:back )?(?:from|off) {_OBJECT}\b")
#: Both of the two that look for a deed anywhere need one of these words, and most sentences have none.
_ANY_GAVE = _rx(rf"\b(?:{promises_guess.by_letter((_GAVE + '|in|arrived|here|back').split('|'))})\b")
_CAME = _rx(rf"^(?P<rest>.{{2,80}}?) (?:is |are |was |were |has been |have been |has |have |all |finally |now )*(?P<verb>{_GAVE}|in|arrived|here|back)\s*[.!]?$")
#: Somebody chasing: "Lena asked about the case studies", "Asked for the case studies again" (whoever was named last).
_CHASED = (
    _rx(rf"\b{_SUBJECT} (?:has |have )?(?:just )?(?:asked|chased|nudged|reminded|pinged)(?: me)?(?: again)? (?:for|about|re) (?P<rest>.+)"),
    _rx(r"^(?:Has |Have )?(?:Asked|Asking|Chased|Chasing|Nudged|Reminded)(?: me)?(?: again)? (?:for|about|re) (?P<rest>.+)"),
)
_NOT = re.compile(r"\b(?:not|never|no|yet to|nothing)\b|n['’]t\b", re.IGNORECASE)
#: "Need to give it back" ends on "back" and nothing has come back.
_UNDONE = re.compile(r"\b(?:to|will|must|need|needs|should|would|can|could)\b|['’]ll\b", re.IGNORECASE)
#: What is news about a place, not somebody's word: "Portugal will show you what a sardine can be".
_AND = re.compile(r",| and | with | plus ")
_YOU = re.compile(r"\s*you\b", re.IGNORECASE)
_TO_SOMEONE = frozenset(
    "send give bring get come reply call ring phone text email message write pay let show help lend make cook ask tell remind invite buy read book order speak talk follow post order".split()
)
_IT = re.compile(r"(?:it|that|this|them|those|these)", re.IGNORECASE)
_PLACED = re.compile(r"\b(?:at|in|near|via|into|around|through|outside)\s+$", re.IGNORECASE)
#: Somebody's thing that is still here, and a second sentence that says it goes back.
_HOLDS = _rx(rf"^(?:I(?:'ve|’ve)? )?{_HAVE} (?P<who>{_WHO})['’]s? (?P<rest>[^,.;]+)")
_GOES_BACK = _rx(rf"^(?:I )?{_MUST} (?:return (?:it|them|that)|(?:give|take|bring|get) (?:it|them|that) back)\b")
#: Somebody's, and nothing that can be handed back.
_NO_THING = re.compile(r"\b(?:number|e?mail|address|word|permission|attention|support|trust|vote|cold|blessing|ok|okay|approval|birthday|party|wedding|meeting|name)\b")
_WHERE = re.compile(r" (?:in|on|at|from|under|behind|here|still)\b.*$")
#: After "I'd", what makes it "I had" or a wish.
_NOT_A_DEED = frozenset(
    "already never always just only be been have had love like rather better prefer hate not lost gone seen left forgotten broken gotten got taken made met "
    "kept told said thought known eaten done heard spent won bought found sent given written paid come run become begun felt think say know want".split()
)

#: Lines that are not the person speaking: a quotation, a heading, code, a table.
_NOT_SAID = re.compile(r"^\s*(?:>|#|\||```|~~~)")
_MARK = re.compile(r"^\s*(?:[-*+]|\d{1,3}[.)])\s+(?:\[(?P<box>[ xX])\]\s+)?")
_SPLIT = re.compile(r"(?<=[.!?;])" + NOT_ABBREVIATED + r"\s+(?=[\"'“‘(]?[A-Z0-9])")
#: "@Ines Varga" is Ines Varga; an address ("a@b") is not a name.
_AT_NAME = re.compile(r"(?<![^\s(“\"'])@(?=[^\W\d_])")
_EMPHASIS = re.compile(r"\*\*|__|`|\[\[|\]\]|(?<!\w)[*_](?=\w)|(?<=\w)[*_](?!\w)")
#: Where the thing promised stops: a reason or a second thought is not part of it.
_CLAUSE = re.compile(r"\s*(?:[;:()]|,? (?:because|since|so that|so we|so I|but|although|though|unless|(?:even )?if|when|once|which|and (?:then|also|I|he|she|they|we))\b|,(?= )).*$", re.IGNORECASE)
_HANGING = re.compile(r"(?:^|[\s,])(?:by|before|on|at|until|till|for|in|from|about|the|this|next|and|to|of|with)$", re.IGNORECASE)
_TIMEY = re.compile(r"\b(?:by|before|on|at|until|till|for|in|this|next)\s*$", re.IGNORECASE)


#: A day that can also be the kind of thing: "a christmas present", "a Friday shirt".
_DAY_KIND = re.compile(rf"(?:christmas(?: day| eve)?|xmas|easter|halloween|new year(?:['’]s)?(?: day| eve)?|{_DAYS})", re.IGNORECASE)
#: What can follow such a day and leave it a day: "Friday morning", "Christmas for the kids".
_STILL_A_DAY = frozenset(
    "for to with at on in by from before after and or the a an about of but so because if when then too though please "
    "morning afternoon evening night lunchtime first latest earliest week weekend is are was will can should i we he she they my".split()
)
_AS_A_DAY = re.compile(r"\b(?:on|by|before|until|till|next|this|last)\s+$", re.IGNORECASE)


def _names_a_kind(before: str, phrase: str, after: str) -> bool:
    noun = re.match(r"\s+([^\W\d_]+)", after)
    return bool(noun) and noun.group(1).casefold() not in _STILL_A_DAY and _DAY_KIND.fullmatch(phrase.strip()) is not None and not _AS_A_DAY.search(before)


def timed(rest: str, written: datetime) -> tuple[str, date | None, bool]:
    """The words without their time, the day it names on the note's own clock, and whether that day is a guess:
    "christmas" in "a christmas present" stays in the words, and is only a hint of when."""
    phrases = recognise.find(rest)
    for start, end, phrase in reversed(phrases):
        when = recognise.resolve(phrase, written)
        if when is None or when.date() < written.date() or rest[end:].startswith(("'s", "’s")):
            continue
        if rest[:start].rstrip().endswith("about"):
            continue  # "text Daniel about the 25th" is what it is about
        if _names_a_kind(rest[:start], rest[start:end], rest[end:]):
            return rest, when.date(), True
        head = _TIMEY.sub("", rest[:start]).rstrip(" ,")
        return f"{head} {rest[end:].lstrip(' ,')}".strip(), when.date(), False
    return rest, None, False

#: Words that carry no meaning when two sentences are held against each other.
_EMPTY = frozenset(
    "a an the of to for from with about on in at by and or my your his her their our its it this that these those some any "
    "me him them us i you we he she they is are was were be been has have had do does did will would can could should back "
    "over up out off again still yet when where who what how whether two three one more last next new next today tomorrow someone something "
    "week weeks day days month monday tuesday wednesday thursday friday saturday sunday soon asap also just now".split()
)
#: Capitalised words a sentence can open on that `common_words` does not hold, or that a verb can follow.
_NOT_PEOPLE = frozenset(
    "monday tuesday wednesday thursday friday saturday sunday january february march april may june july august september "
    "october november december christmas easter today tomorrow yesterday tonight idea note notes todo lesson recipe reminder "
    "everyone someone nobody somebody anybody people it this that these those there he she they we you i who what which "
    "mon tue tues wed thu thur thurs fri sat sun jan feb mar apr jun jul aug sep sept oct nov dec chase still "
    "flight train trip phase version chapter section figure step room price budget invoice launch".split()
)
#: Never read as a name when written small: each is far more often the plain word.
_NEVER_SMALL = frozenset("will may can".split())


@dataclass(frozen=True)
class Line:
    """One thing a sentence says about a promise: that it was made, or that it was kept."""

    kind: str  # "makes" | "keeps" | "chases" (somebody asked again: it raises a promise, and never starts one) | "repays" | "guesses"
    side: str
    who: str  # as written, "" when the sentence names nobody
    what: str  # "Send two case studies"
    quote: str
    words: frozenset[str]
    due: date | None = None
    box: bool | None = None  # its own tick box: ticked, not ticked, or no box at all
    at: int = 0  # the line of the note it is on, for the box
    people: tuple[str, ...] = field(default=())  # everyone the note has named by here
    parts: tuple[frozenset[str], ...] = ()  # what was kept, a set for each thing: "the scope", "the wireframes"
    deed: str = ""  # its plain verb, "" when it names none: what settles it (`ai/promises_deeds.py`)
    others: tuple[str, ...] = ()  # everyone else it is with, when the sentence names several
    guess: bool = False  # `due` is read from the kind of thing it is, not from a day somebody named
    by_hand: bool = False  # a guess because the person said so: the reader saw none in it
    written: datetime | None = None  # when it was put down, when that is not when the note was (`ai/promises_dated.py`)

    @property
    def names(self) -> tuple[str, ...]:
        return (self.who, *self.others) if self.who else ()


_SMALL_THE = re.compile(r"^(?:the|my|our) ")
_ROLE = re.compile(_ROLES)
_KINSMAN = re.compile(rf"\S+'s (?:{_KIN})")
_TOKEN = re.compile(r"[a-zà-öø-ÿ0-9][a-zà-öø-ÿ0-9'’-]*")
_ENDS_S = re.compile(r"['’]s$")


@text_memo.lru(8192)
def who_key(name: str) -> str:
    """The words two spellings of one person share: "the landlord" and "My landlord" are one."""
    low = name.casefold().replace("’", "'").strip()
    return _SMALL_THE.sub("", low).replace("mom", "mum")


def words_of(text: str, *, besides: str = "") -> frozenset[str]:
    """The stems that say what a thing is, without the small words, the time words and the person's own name."""
    skip = _EMPTY | set(who_key(besides).split())
    found = _TOKEN.findall(text.casefold())
    return frozenset(_stem(w) for w in found if _ENDS_S.sub("", w) not in skip and len(w) > 1)


@text_memo.lru(8192)
def _stem(word: str) -> str:
    word = _ENDS_S.sub("", word)
    if len(word) > 4 and word.endswith("ies"):
        word = word[:-3] + "y"
    elif len(word) > 3 and word.endswith("s") and not word.endswith(("ss", "us", "is")):
        word = word[:-1]
    return tag_stem.stem(word)


def names_in(who: str) -> list[str]:
    """The people said together in `who`: "Nell, Rowan and Sam"."""
    return [one for one in _BETWEEN.split(who) if one]


def is_person(name: str, known: frozenset[str], *, opens: bool) -> bool:
    """Whether a capitalised word is somebody. A name the notebook knows always is; a word that opens a sentence is
    capitalised whoever it is, so there it must not be an ordinary word."""
    key = who_key(name)
    if key in known or _ROLE.fullmatch(key) or _KINSMAN.fullmatch(key):
        return True
    first = key.split()[0]
    if first in _NOT_PEOPLE and not (first in common_words.NAME_TOO and " " in key):
        return False
    if first in common_words.NAME_TOO:
        return True
    return first not in _EMPTY and not (opens and _ordinary(first))


def names_somebody(text: str, known: frozenset[str]) -> bool:
    """Whether a line could have anybody in it: somebody the notebook knows, a name or a role, or a word that is no
    ordinary one, for "coffee with tom" in a hurry. Wide on purpose: a no here is final, a yes only costs a look."""
    words = re.findall(r"[^\W\d_]{2,}", text.casefold())
    if any(f" {name} " in f" {' '.join(words)} " for name in known):
        return True
    if any(is_person(one, known, opens=m.start() == 0) for m in _ANYBODY.finditer(text) for one in names_in(m.group(0))):
        return True
    return any(not _ordinary(word) for word in words if word not in _EMPTY and word not in _NOT_PEOPLE and word not in common_words.NAME_TOO)


@text_memo.lru(8192)
def _ordinary(word: str) -> bool:
    """Whether a word is a plain one, in any of its endings: "Decided to buy", "Subscriptions to cancel"."""
    ends = ("", "s", "es", "d", "ed", "ing", "ly")
    return any(word.endswith(end) and word[: len(word) - len(end)] in common_words.WORDS for end in ends) or word.endswith(("tion", "tions", "ment", "ments"))


class _Reader:
    """One note, read top to bottom, remembering who was named last so "she" is somebody."""

    def __init__(
        self,
        content: str,
        written: datetime,
        known: frozenset[str],
        versions: Sequence[promises_dated.Version] = (),
        guesses: frozenset[str] = frozenset(),
    ) -> None:
        self.content, self.written, self.known, self._guesses = content, written, known, guesses
        self._dated = promises_dated.Dated(written, versions)
        self.people: list[str] = []
        self._small = _small_names(known)
        self.found: list[Line] = []
        self._held: tuple[re.Match, str] | None = None  # the last sentence, when it said whose thing is here

    def read(self) -> list[Line]:
        fenced = False
        for number, raw in enumerate(self.content.split("\n")):
            if FENCE.match(raw):
                fenced = not fenced
                continue
            if fenced or not raw.strip():
                continue
            self._dated.line(raw)
            if _NOT_SAID.match(raw):
                if raw.lstrip().startswith("#"):
                    self._meet(raw)
                continue
            mark = _MARK.match(raw)
            box = None if not mark or mark.group("box") is None else mark.group("box") != " "
            said = raw[mark.end():] if mark else raw
            #: Parking a task writes a mark on its line; the promise it is keeps its words, so what was said of it holds.
            body = _EMPHASIS.sub("", said if box is None else task_lines.without_someday(said)).strip()
            for sentence in _SPLIT.split(body):
                sentence = sentence[:_MAX_SENTENCE].strip()
                if sentence:
                    self._sentence(sentence, listed=mark is not None, box=box, at=number)
        return self.found

    # -- one sentence --------------------------------------------------------

    def _sentence(self, sentence: str, *, listed: bool, box: bool | None, at: int) -> None:
        said, before = sentence, len(self.found)
        self.written = self._dated.of(said)
        #: On a task "@Sam" says whose it is (promises_owned.py), unless the line speaks for itself: "I will send @Sam ...".
        if box is None or sentence.startswith("I "):
            sentence = _AT_NAME.sub("", sentence)
        #: A known name written small is read as the name, at the same length, and quoted as it was written.
        if self._small:
            sentence = self._small.sub(lambda m: m.group(0).title(), sentence)
        if not sentence.endswith("?"):
            back = self._repaid(sentence, at)
            line = self._made(sentence, listed, box, at) or self._goes_back(sentence, box, at) or self._chased(sentence, at)
            #: A repayment is its own line, after the loan where one sentence says both.
            self._take(line or (None if back else self._kept(sentence, at)), sentence, said, at)
            if back:
                self.found.append(replace(back, quote=said))
        if self._guesses:
            self._by_hand(said, before, at)
        if self.written != self._dated.written:
            self.found[before:] = [replace(one, written=self.written) for one in self.found[before:]]
        held = _HOLDS.match(sentence)
        self._held = (held, said) if held else None
        self._meet(sentence)

    def _take(self, line: Line | None, sentence: str, said: str, at: int) -> None:
        """Keep what a sentence says of a promise, or the guess it holds."""
        due = promises_guess.read(said, self.written) if line is None or line.kind == "keeps" else None
        if line is not None and due is None:
            found = [line, *(self._and_did(line) if line.kind == "keeps" else ())]
            self.found.extend(replace(one, quote=said) if one.quote == sentence else one for one in found)
        #: What says something about a promise is read as that, never as a guess too: one mark would answer both. What is
        #: still ahead has not been done, whatever "10 quid says the printer jams" looks like.
        if due is not None:
            self.found.append(Line("guesses", "", "", "", said, frozenset(), due, None, at))

    def _by_hand(self, said: str, before: int, at: int) -> None:
        """The person said this sentence is a guess: it is that, and nothing else it was read as."""
        if guess_key(said) in self._guesses and all(one.kind != "guesses" for one in self.found[before:]):
            due = promises_guess.asked_on(said, self.written)
            self.found[before:] = [Line("guesses", "", "", "", said, frozenset(), due, None, at, by_hand=True)]

    def _goes_back(self, sentence: str, box: bool | None, at: int) -> Line | None:
        """"Found Nina's umbrella. Must take it back.": the thing is in the sentence before, which is the one quoted."""
        if self._held is None or not _GOES_BACK.match(sentence):
            return None
        held, quote = self._held
        return self._makes(quote, MINE, held, "give back", box, at)

    def _meet(self, sentence: str) -> None:
        """Remember who this sentence names, so the next one's "her" is them: the first named, its subject, last."""
        for name in reversed(self._named(sentence)):
            self.people = [p for p in self.people if who_key(p) != who_key(name)] + [name]

    def _named(self, text: str) -> list[str]:
        """Who `text` names, in order. "Lena at Northwind" is Lena: a name after "at" or "in" is a place."""
        found = []
        for m in _ANYBODY.finditer(text):
            if _PLACED.search(text[: m.start()]):
                continue
            for i, one in enumerate(names_in(m.group(0))):
                opens = m.start() == 0 and i == 0
                #: "Lent Nina £60" names Nina: the verb it opens on was capitalised with the name.
                first, _, rest = one.partition(" ")
                if opens and rest and not is_person(one, self.known, opens=True) and _ordinary(first.lower()):
                    one, opens = rest, False
                if is_person(one, self.known, opens=opens):
                    found.append(one)
        return found

    def _who(self, said: str, opens: bool, before: str = "") -> str | None:
        """The person a word means. A pronoun is whoever this sentence has named by there, else the last one met."""
        if re.fullmatch(rf"{_PRONOUN}|{_THEM}", said):
            here = self._named(before)
            return here[0] if here else self.people[-1] if self.people else None
        several = names_in(said)
        if all(is_person(one, self.known, opens=opens and i == 0) for i, one in enumerate(several)):
            return said
        return several[0] if is_person(several[0], self.known, opens=opens) else None

    def _made(self, sentence: str, listed: bool, box: bool | None, at: int) -> Line | None:
        until = promises_doubt.made_until(sentence)
        if not until or self._reported(sentence):
            return None
        for side, pattern, how, cue, opens in _MAKES:
            if cue not in sentence:
                continue
            for m in filter(None, (pattern.match(sentence),)) if opens else pattern.finditer(sentence):
                line = self._makes(sentence, side, m, how, box, at) if _said_at(m) < until else None
                if line is not None:
                    return line
        if listed:
            m = _LISTED.match(sentence)
            if m and (line := self._makes(sentence, THEIRS, m, "", box, at)):
                return line
            m = _LISTED_MINE.match(sentence)
            if m and box is not None:
                return self._makes(sentence, MINE, m, "find-who", box, at)
        return None

    def _reported(self, sentence: str) -> bool:
        """The news: "Tesla will deliver fewer cars, analysts said". What Tom said himself is his word."""
        by = promises_doubt.said_by(sentence)
        return bool(by) and not by[0].isupper() and re.fullmatch(_ROLES, who_key(by)) is None

    def _makes(self, sentence: str, side: str, m: re.Match, how: str, box: bool | None, at: int) -> Line | None:
        groups = m.groupdict()
        rest = " ".join(p for p in ((groups.get("rest") or "").strip(), (groups.get("tail") or "").strip()) if p)
        verb = (groups.get("verb") or "").lower()
        verb = _ON_ITS_WAY.get(verb, verb)
        if _denied(sentence, m, how, verb) or self._own_business(side, how, verb, rest):
            return None
        who = self._whom(sentence, m, how, verb, rest)
        if _nothing_owed(side, verb, rest, who):
            return None
        #: The commas of "Nell, Rowan and Sam" are no end of a clause: the list is said with "and" from here.
        if "," in who:
            said, who = who, " and ".join(names_in(who))
            rest = rest.replace(said, who)
        rest, due, guess = timed(rest, self.written)
        what = _thing(how, verb, rest, who)
        if not what:
            return None
        #: "Chase up the invoice from the plumber, he has not sent it": what "it" is was said before.
        #: "I said I would water them" has nobody named before the thing, so what stands before the promise is read.
        told = sentence[: m.start("who" if groups.get("who") else 0)] if _IT.fullmatch(rest.strip(" .,!")) else _bare(rest, verb)
        first, *others = names_in(who)
        words = words_of(_WHERE.sub("", told) if how == "give back" else told, besides=_said_names(who))
        return Line("makes", side, first, what, sentence, words, due, box, at, tuple(self.people), deed=_deed(how, verb), others=tuple(others), guess=guess)

    def _whom(self, sentence: str, m: re.Match, how: str, verb: str, rest: str) -> str | None:
        if how == "will" and _TOLD.search(sentence[: m.start("who")]):
            return None  # "Emma told Paul he'd send it" is Emma's word, not his
        if how in ("find-who", "whose", "mine-not-yet"):
            who = self._made_to(rest, verb)
            hit = _WHOSE.search(rest) if who is None and how == "whose" else None
            return self._who(hit.group("who"), opens=False) if hit else who
        return self._who(m.group("who"), opens=m.start("who") == 0, before=sentence[: m.start("who")])

    def _own_business(self, side: str, how: str, verb: str, rest: str) -> bool:
        """What gives nobody anything ("move house"), what is between two other people ("Ben will send Ana the
        report"), and "I'd" that was "I had"."""
        if how in ("spoken", "whose") and (verb in _NOT_A_DEED or re.fullmatch(_GAVE, verb) or promises_deeds.base(verb) != verb):
            return True
        if verb and promises_doubt.an_idiom(verb, rest):
            return True
        if how != "will":
            return False
        return not promises_doubt.for_us(verb, rest) or self._for_another(rest)

    def _for_another(self, rest: str) -> bool:
        """Whether it goes to somebody named who is not the person writing. "The landlord" is anybody's landlord."""
        if re.search(r"\b(?:me|us|my|our)\b", rest):
            return False
        for hit in (_DIRECT.match(rest), _HANDED_TO.search(rest)):
            if hit is None or rest[hit.end():].startswith(("'s", "’s")):
                continue
            said = names_in(hit.group("who"))[0]
            if re.fullmatch(_THEM, said):
                if said != "her" or re.match(r"\s*(?:$|[.,]|(?:the|a|an|some)\b)", rest[hit.end():]):
                    return True
            elif said[0].isupper() and not re.match(r"The |My |Our ", said) and is_person(said, self.known, opens=False):
                return True
        return False

    def _made_to(self, rest: str, verb: str) -> str | None:
        """"I'll write the launch email for Priya": who it is for is in the words that follow."""
        hit = _recipient(rest)
        if hit and verb in _FOR_ONESELF and rest[hit.end():].startswith(("'s ", "’s ")):
            return None  # "I'll read Tolkien's letters" is nobody's business but mine
        return self._who(hit.group("who"), opens=False) if hit else None

    def _repaid(self, sentence: str, at: int) -> Line | None:
        """"She paid back £25": who (a pronoun is whoever was met last) and how much, "" for all of it."""
        if "back" not in sentence and "repaid" not in sentence and "returned" not in sentence:
            return None
        until = promises_doubt.kept_until(sentence)
        for side, pattern in _REPAID:
            m = pattern.search(sentence)
            if m is None or m.start("who") >= until or _NOT.search(sentence[: m.end()]) or _UNDONE.search(sentence[: m.end()]):
                continue
            here = self._named(sentence[: m.start("who")])
            said = m.group("who")
            who = (here or self.people or [None])[-1] if re.fullmatch(rf"{_PRONOUN}|{_THEM}", said) else self._who(said, opens=m.start("who") == 0)
            if not who:
                return None
            money = re.search(MONEY, sentence[m.start() :])
            return Line("repays", side, names_in(who)[0], money.group(0) if money else "", sentence, frozenset(), None, None, at, tuple(self.people))
        return None

    def _chased(self, sentence: str, at: int) -> Line | None:
        for pattern in _CHASED:
            m = pattern.search(sentence)
            if m is None or _NOT.search(sentence):
                continue
            said = m.groupdict().get("who") or "they"
            who = self._who(said, opens=m.start() == 0, before=sentence[: m.start()])
            words = words_of(_bare(m.group("rest")), besides=_said_names(who or ""))
            if who and words:
                first, *others = names_in(who)
                return Line("chases", MINE, first, "", sentence, words, None, None, at, tuple(self.people), others=tuple(others))
        return None

    def _kept(self, sentence: str, at: int) -> Line | None:
        until = promises_doubt.kept_until(sentence)
        if not until or _NOT.search(sentence[:until]):
            return None
        for side, m, rest, deed in self._deeds_in(sentence, until):
            groups = m.groupdict()
            who = self._did_it(sentence, m, side, rest)
            if who is None:
                continue
            verb = (groups.get("verb") or "").lower()
            several = names_in(who)
            besides = _said_names(who)
            words = words_of(rest, besides=besides)
            parts = tuple(filter(None, (words_of(part, besides=besides) for part in _AND.split(rest))))
            people = tuple(dict.fromkeys((*self.people, *several)))
            done = _with_back(promises_deeds.base(verb), rest) if verb else deed
            return Line("keeps", side, several[0] if several else "", verb, sentence, words, None, None, at, people, parts, done, others=tuple(several[1:]))
        return None

    def _deeds_in(self, sentence: str, until: int) -> Iterator[tuple[str, re.Match, str, str]]:
        """Every way the sentence says something was done, up to where it turns to doubt."""
        gave = _ANY_GAVE.search(sentence)
        for side, pattern, deed in _KEEPS:
            m = pattern.search(sentence) if gave or pattern not in (_THEY_GAVE, _CAME) else None
            if m is None or _said_at(m) >= until:
                continue
            rest = m.groupdict().get("rest") or ""
            if not _UNDONE.search(rest if pattern is _CAME else sentence[: m.start()] if pattern is _GOT else ""):
                yield side, m, rest, deed

    def _and_did(self, first: Line) -> list[Line]:
        """"Called Priya and sent the scope" is two deeds, both hers."""
        if not first.deed or first.deed == "arrive":
            return []
        found = []
        for m in _AND_DID.finditer(first.quote, 0, promises_doubt.kept_until(first.quote)):
            hit = _recipient(m.group("rest"))
            who = self._who(hit.group("who"), opens=False) if hit else None
            several = names_in(who) if who else list(first.names)
            words, deed = words_of(m.group("rest"), besides=_said_names(" and ".join(several))), _with_back(promises_deeds.base(m.group("verb")), m.group("rest"))
            found.append(Line("keeps", first.side, several[0] if several else "", m.group("verb"), first.quote, words, None, None, first.at, first.people, (words,), deed, others=tuple(several[1:])))
        return found

    def _did_it(self, sentence: str, m: re.Match, side: str, rest: str) -> str | None:
        """Who a deed is with: whoever did it, or whoever I did it for. "" names nobody, None is no person."""
        if side == MINE:
            hit = _recipient(rest) or _WHOSE.search(rest)
            return (self._who(hit.group("who"), opens=False) or "") if hit else ""
        said = m.groupdict().get("who")
        return self._who(said, opens=m.start("who") == 0, before=sentence[: m.start("who")]) if said else ""


#: "Tom owes me nothing else" says there is no debt.
_NOTHING = re.compile(r"\s*(?:nothing|no money|not a (?:thing|penny))\b", re.IGNORECASE)
#: A sum as a note writes one.
MONEY = r"[£$€]\s?\d(?:[\d,]*\d)?(?:\.\d\d?)?"
_SINCE = r"(?: has| have|'s|’s)? (?:(?:since|just|finally|now|already|then|also) )?"
_HANDED_BACK = (
    rf"(?:(?:paid|gave|sent)(?: (?:me|us))?(?: (?:{MONEY}(?: of it)?|it all|the money))? back|paid back|repaid(?: me| us)?|"
    rf"(?:returned|brought back) (?:it|that|them|the money)|(?:gave|brought) (?:it|that|them) back)"
)
#: Money or a thing that has come back, said without its name: "She paid back £25", "He gave it back", "Paid Jo back".
_REPAID = (
    (THEIRS, _rx(rf"(?:^|[,;] |\band ){_SUBJECT}{_SINCE}{_HANDED_BACK}\b")),
    (THEIRS, _rx(rf"^(?:I(?:'ve|’ve| have)? )?(?:[Gg]ot|[Rr]eceived) (?:it|that|them|{MONEY}(?: of it)?|the money|my money) back (?:from|off) {_OBJECT}\b")),
    (MINE, _rx(rf"(?:^|[,;] |\band )(?:I )?(?:(?:have|since|just|finally) )?(?:[Pp]aid|[Gg]ave) {_OBJECT} (?:{MONEY} )?back\b")),
    (MINE, _rx(rf"(?:^|[,;] |\band )(?:I )?(?:(?:have|since|just|finally) )?[Pp]aid back {_OBJECT}\b")),
)


def _nothing_owed(side: str, verb: str, rest: str, who: str | None) -> bool:
    """Nobody is named, it is aimed at the writer ("send you"), or it is only an errand: "call the plumber" is a job
    to do, not a word given to anybody (L-chat-3662), where "call the plumber back" is owed."""
    if who is None or _YOU.match(rest) or _NOTHING.match(rest):
        return True
    return side == MINE and verb in _RINGING and not re.search(r"\bback\b", rest) and all(_THE_ROLE.fullmatch(one) for one in names_in(who))


_RINGING = frozenset({"call", "ring", "phone"})
_THE_ROLE = re.compile(rf"[Tt]he (?:{_ROLES})")


#: The sentences that say it happened: (side, pattern, the deed when the sentence has no verb of its own).
_KEEPS = ((MINE, _I_GAVE, ""), (THEIRS, _HEARD, "reply"), (THEIRS, _GOT, "arrive"), (THEIRS, _THEY_GAVE, ""), ("", _CAME, ""), (MINE, _I_DID, ""))


def _said_names(who: str) -> str:
    """The words of everyone in `who`, to leave out of what the thing is."""
    return " ".join(who_key(one) for one in names_in(who))


@text_memo.lru(8)
def _small_names(known: frozenset[str]) -> re.Pattern[str] | None:
    """The known names to read as names when written small: "buy gene a present". One that is also a word ("mark",
    "rose") only where a person goes."""
    plain, words = [], []
    for name in sorted(known, key=len, reverse=True):
        if name in _NOT_PEOPLE - common_words.NAME_TOO or name in _NEVER_SMALL or not re.fullmatch(r"[^\W\d_]{2,}", name) or re.fullmatch(_ROLES, name):
            continue
        (words if name in common_words.NAME_TOO or _ordinary(name) else plain).append(re.escape(name))
    ways = [rf"\b(?:{promises_guess.by_letter(plain)})\b"] if plain else []
    if words:
        one = f"(?:{promises_guess.by_letter(words)})\\b"
        #: The name is looked for before what stands in front of it: there are few places with one.
        ways.append(rf"\b(?={one})(?:(?<=\bto )|(?<=\bfor )|(?<=\band )|(?<=\bbuy )|(?<=\bget )|(?<=\bsend )|(?<=\bcall )|(?<=\bowe )|(?<=, )|(?<=& )){one}")
    return re.compile("|".join(ways)) if ways else None


def _recipient(rest: str) -> re.Match | None:
    """Who the words after a verb hand it to: "Clara's notes to Yusuf" is his, "Priya's scope" is about hers."""
    first = _DIRECT.match(rest)
    if first and not rest[first.end():].startswith(("'s ", "’s ")):
        return first
    return _INDIRECT.search(rest) or first


def _said_at(m: re.Match) -> int:
    """Where a pattern's own words are: its verb, else where it starts."""
    return m.start("verb") if m.groupdict().get("verb") else m.start()


def _with_back(deed: str, rest: str) -> str:
    """"Gave Dan his drill back" is giving back."""
    first = deed.partition(" ")[0]
    return f"{first} back" if first in ("give", "bring", "send", "take", "hand") and re.search(r"\bback\W*$", rest) else deed


def _deed(how: str, verb: str) -> str:
    if how in ("not-yet", "mine-not-yet"):
        return promises_deeds.base(verb)
    return verb or _DEEDS.get(how, "")


def _denied(sentence: str, m: re.Match, how: str, verb: str) -> bool:
    """A sentence that says no: "I won't send it". "Hasn't sent" is the one way of saying no that is a promise."""
    if how in ("silence", "mine-not-yet"):
        return False
    if how == "not-yet":
        return re.fullmatch(_GAVE, verb) is None
    return _NOT.search(sentence[: m.start("rest")] if m.groupdict().get("rest") else sentence) is not None


def _bare(rest: str, verb: str = "") -> str:
    #: "ask if the room is free": the question is the thing.
    if verb in ("ask", "check", "find out", "let") and (asked := _QUESTION.match(rest)):
        return rest[: asked.end()] + _CLAUSE.sub("", rest[asked.end():])
    return _CLAUSE.sub("", rest)


#: What a promise with no verb of its own is read as. "owe" keeps the words as they are: "Owe Mum a call".
_SAYS = {"send": "send", "give back": "give back", "waiting": "", "reply": "reply about", "silence": "reply about", "owe": ""}
_DEEDS = {"send": "send", "give back": "give back", "reply": "reply", "silence": "reply"}
_QUESTION = re.compile(r"^(?:[^\s,.;]+ ){0,3}?(?:if|whether)\b")
def _to_nobody(verb: str, rest: str, who: str) -> str:
    """The words with the person taken out of either end of them, since the row says who."""
    named = _DIRECT.match(rest)
    #: "send her two case studies" is to her; "look over her CV" is about hers.
    if named and named.group("who") in ("her", "them", "him") and verb and verb.split()[0] not in _TO_SOMEONE:
        named = None
    #: "send Nell, Friday's notes" reads `who` as Nell alone, so only Nell comes off the front.
    end = 0
    if named:
        said = named.group("who")
        end = named.start("who") + len(who) if said != who and said.startswith(who) else named.end()
    if named and not rest[end:].startswith(("'s", "’s")):
        rest = rest[end:].strip(" .,")
        rest = f"them {rest}" if verb == "let" else rest
    trailing = re.search(rf"\s(?:to|for|from) {re.escape(who)}$", rest)
    if trailing:
        rest = rest[: trailing.start()]
    while _HANGING.search(rest):
        rest = _HANGING.sub("", rest).strip(" ,")
    return rest


def _thing(how: str, verb: str, rest: str, who: str) -> str:
    """The promise as a list would say it: "Send two case studies"."""
    rest = _bare(rest, verb).strip(" .,!")
    if how == "and-tell":
        return _short(f"{verb} {rest}")
    rest = _to_nobody(verb, rest, who)
    if how in ("", "find-who", "spoken", "whose", "will"):
        say = verb
    elif how in ("not-yet", "mine-not-yet"):
        say = promises_deeds.base(verb)
    else:
        say = _SAYS[how] if rest else {"reply": "reply", "silence": "reply", "waiting": "reply"}.get(how, "")
    if how == "give back":
        #: "Lent Sara another £10" goes back as the £10.
        rest = re.sub(r"^(?:another|a further|an extra|a second) ", "", rest)
        #: "the drill for the shelves" goes back as the drill.
        rest = _WHERE.sub("", re.sub(r" (?:for|to|so) .*$", "", rest))
        if _NO_THING.search(rest):
            return ""
        rest = f"the {rest}" if rest and not re.match(r"(?i)(?:the|a|an|some|my|our|his|her|their|\d)\b", rest) else rest
    text = " ".join(f"{say} {rest}".split())
    if not text or (how in ("send", "give back", "owe") and not rest):
        return ""
    return _short(text)


def _short(text: str) -> str:
    if len(text) > _MAX_WHAT:
        text = text[:_MAX_WHAT].rsplit(" ", 1)[0] + "…"
    return text[0].upper() + text[1:]


#: One pass over a whole note before any sentence is split: a note with none of these says nothing here.
_WORTH = re.compile(
    rf"['’](?:ll|d|s)\b|\blet me\b|\bno(?:thing)?\b|\bwill\b|\bsaid\b|\bto\b|\b(?:owes?|promised|told|borrowed|lent|waiting|asked|heard|still|found|is|are|need|needs|must|wants?|chase|got|received|"
    rf"arrived|back|{_GAVE})\b|n['’]t\b|\[[ xX]\]",
    re.IGNORECASE,
)


class _Listener(_Reader):
    """The sentences a note is read as, and nothing read in them."""

    def __init__(self, content: str) -> None:
        super().__init__(content, datetime.min, frozenset())
        self.heard: list[str] = []

    def _sentence(self, sentence: str, **_) -> None:
        self.heard.append(sentence)


def sentences(content: str) -> list[str]:
    """Every sentence of a note that could hold a promise or a guess: no heading, no quotation, no code."""
    listener = _Listener(content)
    listener.read()
    return listener.heard


def key_of(quote: str) -> str:
    """A short hash of a sentence: what a mark is kept under, so its words are not."""
    return hashlib.sha256(_SPACES.sub(" ", quote).strip().casefold().encode()).hexdigest()[:16]


def guess_key(quote: str) -> str:
    """A guess is one guess however its sentence is ended: "." made "!" does not ask it again."""
    return key_of(quote.rstrip(".!… "))


def read_note(
    content: str,
    written: datetime,
    known: frozenset[str] = frozenset(),
    versions: Sequence[promises_dated.Version] = (),
    guesses: frozenset[str] = frozenset(),
) -> list[Line]:
    """Every promise made or kept in one note, in the order it is written. `written` is the note's own clock, which
    "by Friday" is read on; `known` is the people this notebook has met (`who_key` form); `versions` are what the note
    said before each edit, for the sentences added since; `guesses` are the keys of those the person marked as guesses."""
    if not content or not (guesses or _WORTH.search(content) or promises_guess.worth(content)):
        return []
    if end := properties.block_end(content):  # its properties are facts, not sentences; the lines keep their numbers
        content = "\n" * content.count("\n", 0, end) + content[end:]
    return _Reader(content, written, known, versions, guesses).read()
