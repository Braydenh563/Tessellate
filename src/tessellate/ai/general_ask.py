"""What a question asks for when a model runs: the person's own notes, or something anyone could teach.

"Teach me the quadratic equation" was sent with six unrelated notes and the rule "ONLY the notes", so the
model refused to teach (INBOX 1997, L-chat-3653). A question about the person ("my", "I wrote", a day they
lived) is still the notes' alone; a general one that no note answers goes to the model with no notes at
all, and the app says so in one plain line (`NOT_FROM_NOTES`).

A question can also read either way: "how is the basil" is the person's plant or anyone's. Its words may match a
note (`may_be_own`), and only when none does is it general, with the model told not to guess at the person's life.
"""

from __future__ import annotations

import re

from tessellate.ai import meaning, particular
from tessellate.core.calendar_words import WEEKDAY_ALT_LOWER

#: Under a taught answer, said by the app and never left to the model.
NOT_FROM_NOTES = "This is general knowledge from the model, not from your notes."

#: Under something the model made or reworked (a poem, a translation), which is no knowledge at all.
WRITTEN = "Written by the model, not from your notes."
#: Under something it wrote with a note in hand (a letter with the council's reference in it).
WRITTEN_WITH = "Written by the model with your notes to hand. Check what it says before you use it."
#: Under an answer that used a note and added to it.
PARTLY = "Part of this is general knowledge from the model, not from your notes."
#: Under an answer that may be about one thing of the person's ("when is the boiler service") and no note holds: told to
#: say so, a small model still gave a date.
A_GUESS = "None of your notes say this. It is general knowledge from the model, and a guess about anything of your own."
#: Under an answer about the person that states nothing any note holds (`own_facts`), and may still be right.
NOT_SAID = "Your notes don't say this, so check it before you rely on it."
#: Every line the app itself puts under a model's answer to say where it is from.
MARKS = (NOT_FROM_NOTES, WRITTEN, WRITTEN_WITH, PARTLY, A_GUESS)
#: The ones that say no note is behind the answer at all.
NONE_USED = (NOT_FROM_NOTES, WRITTEN, A_GUESS)
#: Ends a question the person sent on to the model after their notes had no answer: the one press From your notes
#: offers (`offered`), read back here (`sent_on`), and typed by hand just as well.
FROM_KNOWLEDGE = "from general knowledge"

#: What a person does with a thing of their own: "where do I keep the spare key" is asked of nobody else.
_OWN_PLACE = r"keep|store|put|leave|hide|park|take (?:it|this|that|them)"
#: "Teach me", "can you show me", "I want to learn": the asking, whose "me" and "I" are nobody's notes.
_FRAME = re.compile(
    r"^(?:(?:hey|hi|ok|okay|so|and|please|atlas|well|now|then)[, ]+)*"
    r"(?:(?:can|could|would|will) you (?:please )?|please )?"
    r"(?:(?:teach|tell|show|give|help|remind|walk|talk|write|make|create|draft|compose|build|plan|quiz|test|sing|suggest|recommend|draw) (?:me|us)\b(?: through)?"
    r"|explain (?:to )?(?:me|us)\b"
    r"|i(?:'d| would)? (?:want|need|like|have) to (?:learn|know|understand|see)|i (?:do not|don't|dont|can't|cannot) (?:understand|get|remember)"
    r"|(?:how do|(?:how|where) (?:can|could|should|would)) (?:i|we)\b|where do (?:i|we)\b(?! (?:" + _OWN_PLACE + r")\b)|(?:can|could|should) (?:i|we)\b|do you know)",
    re.IGNORECASE,
)
#: An "I" that is anyone: "what should I say in an interview", "like I'm five", "and ask me a question", "help me with".
_ANYONE = re.compile(
    r"\b(?:(?:what|how|when|where|which|why|who)(?: \w+){0,2} (?:should|can|could|might) (?:i|we)"
    r"|(?:like|as if) i(?:'m| am| were) \w+|(?:ask|give|tell|show|teach|test|quiz|help) (?:me|us)(?: with)?)\b",
    re.IGNORECASE,
)
#: "My" work that anyone could help with, when the work itself is in the message.
_MY_WORK = re.compile(
    r"\b(?:my|our) (?:\w+ ){0,2}(?:homework|code|script|program|function|query|regex|formula|equation|essay|paragraph|sentence|email|letter|cv|resume|grammar|spelling)\b",
    re.IGNORECASE,
)
#: What the material of a request follows: "fix the grammar: ...", "why does this code fail: ...", "throws IndexError: ...".
_HANDS_OVER = re.compile(
    r"^[^:]*\b(?:translate|fix|correct|proofread|rewrite|rephrase|reword|paraphrase|shorten|simplify|summari[sz]e|solve|explain|factori[sz]e|homework|this|error|\w+error|exception|code)\b[^:]*:\s",
    re.IGNORECASE,
)
_QUOTED = re.compile(r"```.*?```|`[^`]+`|\"[^\"]+\"|\u201c[^\u201d]+\u201d|(?<!\w)'[^']+'(?!\w)", re.DOTALL)
#: "I have a headache, what helps": what is told first is the setting, and the asking after it is about nobody.
_THEN_ASKS = re.compile(r"[,.;:?!]\s*(?:so |and |but )?((?:what|how|why|which|any|is it|are there|should|could|can) .+)$", re.IGNORECASE)
_SOMEONE = re.compile(r"\b(?:he|she|they|him|her|them|his|their|did|was|were)\b", re.IGNORECASE)
#: Sent to the notebook rather than answered: what is made is kept as something, which is a tool's work.
_KEPT = re.compile(
    r"\b(?:and|then) (?:save|add|file|keep|store|put|pin)\b|\b(?:save|add|file|put|pin) (?:it|this|that|them)\b"
    r"|\b(?:an?|new|the) (?:\w+ ){0,2}(?:board|document|doc|mind ?map|page|space|folder|checklist)\b",
    re.IGNORECASE,
)
#: "What should I do next": the person's own work, whatever word order it wears.
_WHAT_NEXT = re.compile(r"\b(?:should|can|could) (?:i|we) (?:do|focus|work|start|finish|prioriti[sz]e|catch|remember|not forget)\b(?: (?:on|with|up|next|first|now))*[?.! ]*$", re.IGNORECASE)
_PERSONAL = re.compile(r"\b(?:i|i'm|im|i've|ive|i'd|i'll|me|my|mine|myself|we|we're|our|ours|us)\b", re.IGNORECASE)
_NOTEBOOK = re.compile(
    r"\b(?:notes?|notebook|entr(?:y|ies)|journals?|diary|saved|wrote|written|jotted|captured|categor(?:y|ies)|tag(?:s|ged)?|reminders?|to-?dos?|tasks?)\b",
    re.IGNORECASE,
)
#: "Who wrote Hamlet", "who saved the most goals": somebody's work in the world, though the notebook's own words ask it.
_WHO_MADE = re.compile(r"^(?:who|which \w+)(?:'s| is| was| has| had)? (?:wrote|written|saved|captured)\b", re.IGNORECASE)
#: A day or a stretch of days near now, or whose thing comes next: what was done in it is the notebook's.
_NEAR_NOW = re.compile(
    r"\b(?:today|tonight|yesterday|tomorrow|lately|recently|(?:this|last|next|past) (?:week|weekend|month|year|night|few)"
    r"|whose (?:\w+ ){1,2}is (?:it|next|first|soonest|coming up)|next (?:birthday|anniversary|appointment|meeting)"
    r"|" + WEEKDAY_ALT_LOWER + r")\b",
    re.IGNORECASE,
)
#: "Best way to learn guitar", with no asking word before it.
_BEST_WAY = r"(?:the )?(?:best|easiest|quickest|fastest|cheapest|simplest|safest|right) (?:ways?|method|places?|time|exercises?|foods?) (?:to|for|of)"
#: How a question or a request for a thing to be made opens. Anything else ("the boiler is broken") keeps the notes' path.
_ASKS = re.compile(
    r"^(?:teach|explain|define|describe|compare|contrast|write|compose|draft|invent|suggest|recommend|solve|prove|derive|convert|outline|translate|(?:the )?differences? between|(?:the )?(?:definition|meaning) of|(?:some )?(?:tips|ideas|advice) (?:for|on)"
    r"|what|what's|whats|which|who|who's|whom|whose|why|when|where|how|is|are|was|were|does|do|did|can|could|should|would|will"
    r"|(?:give|tell|help|walk|talk) (?:me|us)|show (?:me|us) (?:how|why|what|an?|the (?:steps|way|difference))|i (?:want|need|like|do not|don't|dont|can't|cannot)|i'd like"
    r"|(?:list|name|give) (?:the )?(?:\d+|two|three|four|five|ten|some|a few)"
    #: Work on words, sums and code.
    r"|translate|proofread|rewrite|rephrase|reword|paraphrase|correct|(?:fix|improve|check) (?:the|this|my) (?:\w+ )?(?:grammar|spelling|punctuation|code|sentence|paragraph|essay|email|letter)"
    r"|simplify|factori[sz]e|integrate|differentiate|calculate|evaluate|debug|refactor|implement|brainstorm|act as|pretend|role ?-?play|imagine"
    r"|(?:make|create|build|plan|design) (?:me |us )?(?:an?|some)|(?:quiz|test) (?:me|us) on|summari[sz]e the (?:\w+ ){0,2}(?:plot|story|book|novel|play|film|movie|theory|history|causes?|arguments?)"
    #: A thing asked for by its name alone.
    r"|(?:the )?(?:main |key )?(?:difference|differences|similarities) between|pros and cons|(?:dis)?advantages|(?:the )?(?:meaning|definition|history|causes|origin|formula|recipe|symptoms|benefits|rules|etymology) (?:of|for)"
    r"|(?:synonyms|antonyms|rhymes|tips|ideas|advice|steps|examples|ways|alternatives) (?:for|of|on|to|about|with)"
    rf"|{_BEST_WAY})\b",
    re.IGNORECASE,
)
#: A sum or an equation on its own.
_SUM = re.compile(r"^(?=.*\d)(?=.*[=^+*/\u00b2\u00b3\u221a])[\d\sa-z^+\-*/=().,\u00b2\u00b3\u221a\u00d7\u00f7]{3,}$", re.IGNORECASE)
_LONG_WORD = re.compile(r"[a-z]{4,}", re.IGNORECASE)
#: Questions that ask how one known thing is, was or will be: "how is the basil", "what time is the dentist".
_ONE_THING = re.compile(
    r"^(?:(?:what time|what day|what date|when|where|how)(?:'s| is| are| was| were| did| does| do| will) (?:the|that|this) "
    r"|how (?:often|much|many|long|far|old|big)\b.*\bthe |(?:is|are|was|were|did|does|has|have|will) the "
    r"|(?:what|which|who)(?:'s| is| are| was| were) the (?!.*\b(?:of|between|for|to|in)\b))",
    re.IGNORECASE,
)
#: What needs today's facts, which a model does not hold and a web search does.
_FRESH = re.compile(
    r"\b(?:latest|newest|current(?:ly)?|right now|up to date|today|tonight|yesterday|tomorrow|this (?:week|month|year)|news|headlines?|weather|forecast|price|prices|stock|score|scores|release date|open now|20[2-9]\d)\b",
    re.IGNORECASE,
)
#: How a bare topic does not open: an instruction to the app, or a word that points at what came before.
_NOT_A_TOPIC = re.compile(
    r"^(?:show|open|find|search|list|have|do|does|add|make|delete|remove|move|rename|edit|save|pin|undo|redo|go|get|set|turn|start|stop|see|look|the|this|that|these|those|it|yes|no|ok|okay|and|but|or|what|which|who|when|where|why|how|call|buy|email|text|ring|book|pay|send)\b",
    re.IGNORECASE,
)
#: "Who is Dana": one name nobody famous needs, asked as a person in the notes would be.
_WHO_IS = re.compile(r"^(?:who(?:'s| is| was)|when(?:'s| is)|where(?:'s| is)) [a-z][a-z'-]*\??$", re.IGNORECASE)
#: What comes before the asking. "Can you" goes too: "can you explain tides" asks, "can you delete the old ones" does not.
_LEAD = re.compile(r"^(?:(?:hey|hi|ok|okay|so|and|please|atlas|well|now|then|(?:can|could|would|will) you)[, ]+)+", re.IGNORECASE)

#: Words that ask and name no subject, so a note that holds one is not a match on it.
_ASKING = frozenset(
    "a an the of to in on at for from by with and or but if so as is are was were be been am do does did done can could should would will shall may might must "
    "has have had having what which who whom whose why when where how that this these those there here it its they them their he she his her you your "
    "i me my mine we us our im ive id ill whats teach explain define describe compare contrast write compose draft suggest recommend give tell show help "
    "walk talk through name list outline please some any about between into than then not no yes more most much many work works working example examples "
    "summarise summarize instance mean means meaning thing things way ways like want need know learn understand get got make made use used using good best difference note notes notebook written wrote anything everything something "
    "find say said says saying long often just also really very bit simple simply basics basic idea ideas "
    "simply simple simpler again detail details further go on continue keep going shorter longer elaborate expand clarify rephrase reword another one it both two three else exactly needed".split()
)

_EXAMPLE = re.compile(
    r"^(?:(?:ok|okay|and|so|please|cool|great|now|thanks)[, ]+)*(?:(?:can|could|would|will) you (?:please )?)?"
    r"(?:(?:show|give|tell|write|do|try)(?: (?:me|us))? )?(?:an?|another|one|one more|some|a few|more|two|three)?\s*(?:quick |simple |worked |real |concrete |easy |other |more )*"
    r"examples?(?: of (?:it|that|this|those|one))?(?: please| pls| then| now)?[.?! ]*$"
    r"|^(?:like what|such as|for (?:example|instance)|e\.?g\.?)[.?! ]*$",
    re.IGNORECASE,
)


#: "Tell me when the lease ends" asks what the rest asks.
_TELL = re.compile(r"^(?:tell|show|give|remind) (?:me|us) (?=(?:what|when|where|who|which|how|whose)\b)", re.IGNORECASE)


def _tidy(question: str) -> str:
    return " ".join((question or "").replace("\u2019", "'").split())


#: "How do I look after the fern": the asking in two words or more, so the fern alone is the subject.
_CARE = re.compile(r"\b(?:look(?:ing)? after|tak(?:e|ing) care of|car(?:e|ing) for|deal(?:ing)? with|go(?:ing)? about)\b", re.IGNORECASE)


def subject_stems(question: str) -> set[str]:
    """The stems of the words the question is about, without the words that only ask."""
    return {meaning.stem(w) for w in meaning.words_of(_CARE.sub(" ", _tidy(question))) if w not in _ASKING and (len(w) > 1 or w.isdigit())}


#: What joins two things asked about at once: "compare gym and running" asks about each.
_JOINED = re.compile(r",|\b(?:and|or|vs\.?|versus|with|against)\b", re.IGNORECASE)


#: What a question measures by, which is never its subject: a note on "two weeks until the exam" is not on the wedding, and
#: "how many days until the dentist" is about the dentist.
_MEASURES = frozenset(meaning.stem(w) for w in (
    "second seconds minute minutes hour hours day days week weeks month months year years time times date until till since ago left cost costs price amount total due number count last looked seen checked"
).split())


def subjects(question: str) -> list[set[str]]:
    """The stems of each thing the question asks about, without what it measures by when it names something else."""
    found = [stems for part in _JOINED.split(_tidy(question)) if (stems := subject_stems(part))]
    return [stems - _MEASURES or stems for stems in found]


def _asked_of(text: str) -> str:
    """The asking alone: without the material it hands over, and without what was told before it."""
    if handed := _HANDS_OVER.match(text):
        text = handed.group(0)
    text = _QUOTED.sub(" ", text)
    after = _THEN_ASKS.search(text)
    if after and not _SOMEONE.search(after.group(1)) and not _PERSONAL.search(_FRAME.sub(" ", after.group(1), count=1)):
        return after.group(1)
    return text


def is_personal(question: str) -> bool:
    """Whether the question is about the person, their days or their notes."""
    text = _asked_of(_tidy(question))
    if _NOTEBOOK.search(_WHO_MADE.sub(" ", text, count=1)) or _NEAR_NOW.search(text) or _WHO_IS.match(text) or _WHAT_NEXT.search(text):
        return True
    text = _FRAME.sub(" ", text, count=1)
    if _HANDS_OVER.match(_tidy(question)) or re.search(r"\bhelp\b", _tidy(question), re.IGNORECASE):
        text = _MY_WORK.sub(" ", text)
    return bool(_PERSONAL.search(_ANYONE.sub(" ", text)))


#: "Summarise everything", "recap the week": the notebook is what there is to sum up.
_THE_WHOLE = re.compile(
    r"^(?:summari[sz]e|sum up|recap|review|go (?:over|through)) (?:it all|everything|all|(?:the |this |last |my |today|yesterday)(?:day|week|month|year|morning|weekend)?)\W*$",
    re.IGNORECASE,
)


#: Advice asked for one's own case: "how do I fix my printer" needs what anyone knows, and "my" only says whose it is. What
#: only the notebook could say is not advice: what one did, feels, knows or usually does, and anything about its days.
_ADVICE = re.compile(
    r"(?:^|[,.;:?!] (?:so |and |but )?)(?:how (?:can|could|should|would|do|might) (?:i|we) (?!know|get to)\w+"
    r"|what (?:can|could|should|would|do) (?:i|we) (?:\w+ ){1,3}(?:about|for|to|with|if|when|instead)\b"
    r"|why (?:do|does|is|are|am|won't|can't|doesn't|isn't|don't) (?:my|our|i|we)\b"
    r"|(?:give|suggest|recommend|offer)(?: me| us)? (?:some |a few |any |\w+ )?(?:ideas?|tips?|advice|suggestions?|ways|options)\b"
    r"|(?:any|some) (?:ideas?|tips?|advice|suggestions?)\b|should (?:i|we) \w+|is it (?:ok|okay|normal|safe|worth|bad|rude|fine|too late) \w+)"
    r"|\bwhat (?:should|can|could) (?:i|we) do\W*$|\bwhat (?:helps|works|would help)\W*$",
    re.IGNORECASE,
)


#: Asked of oneself, not for advice: only the person, or their notes, could say.
_OF_ONESELF = re.compile(r"^how (?:do|am|are) (?:i|we) (?:feel|look|usually|normally|typically|spend|rate|rank|compare|sound|doing)\b|^what do (?:i|we) (?:like|have|own|owe|remember|think|want|love|hate|prefer|usually|believe)\b|^what do i (?:\w+ly |already )?know\b", re.IGNORECASE)


def is_on_notes(question: str) -> bool:
    """Whether it names the notebook itself: "what do my notes say about shoes"."""
    return bool(_NOTEBOOK.search(_tidy(question)))


#: "What should I wear for the choir thing": an occasion of theirs that only the notes know.
_THEIR_OCCASION = re.compile(r"\bfor (?:the|this|that) (?:\w+ ){0,2}(?:thing|do|event)\b", re.IGNORECASE)


def is_advice(question: str) -> bool:
    """Whether it asks what to do in the asker's own case, which a model can answer with no note on it."""
    text = _LEAD.sub("", _tidy(question))
    if _NOTEBOOK.search(text) or _NEAR_NOW.search(text) or _WHAT_NEXT.search(text) or _KEPT.search(_asked_of(text)) or _OF_ONESELF.match(text):
        return False
    return bool(subject_stems(text)) and bool(_ADVICE.search(text)) and not _THEIR_OCCASION.search(text)


def is_general(question: str) -> bool:
    """Whether a model may answer this from what it knows when no note does. A turn that names no subject ("do the
    thing", "what's this?") is not one, and neither is one that asks after a thing of somebody's life."""
    text = _LEAD.sub("", _tidy(question))
    if not subject_stems(text) or _KEPT.search(_asked_of(text)) or _THE_WHOLE.match(text) or _OF_ONESELF.match(_asked_of(text)):
        return False
    if (_SUM.match(text) and not _LONG_WORD.search(text)) or is_advice(text):
        return True
    asks = _ASKS.match(text) or _ASKS.match(_asked_of(text)) or (_HANDS_OVER.match(text) and _MY_WORK.search(text))
    if not asks or is_personal(text):
        return False
    #: Words to be made or reworked name no fact to look up: "a regex that matches an email address".
    return is_made(text) or bool(_HANDS_OVER.match(text)) or not particular.asks_one_thing(_TELL.sub("", text))


def brings_its_work(question: str) -> bool:
    """Whether the thing to work on is in the message ("factorise: ...", "fix this code: ..."), so neither the notes nor
    the app's help is what it asks."""
    return bool(_HANDS_OVER.match(_LEAD.sub("", _tidy(question)))) and is_general(question)


def asks_help_with_work(question: str) -> bool:
    """"Can you help me with my homework", the work itself not in the message yet: help with that, not the app's help page."""
    text = _LEAD.sub("", _tidy(question))
    return bool(re.match(r"help (?:me|us)\b", text, re.IGNORECASE) and _MY_WORK.search(text)) and is_general(question)


def is_kept(question: str) -> bool:
    """Whether what is made is to be put somewhere ("... and save it"), which is a tool's work."""
    return bool(_KEPT.search(_tidy(question)))


def is_topic(question: str) -> bool:
    """A subject and nothing else ("photosynthesis", "Pythagoras theorem"): looked for in the notes first."""
    text = _tidy(question).rstrip("?.! ")
    return len(text.split()) <= 4 and bool(subject_stems(text)) and not _NOT_A_TOPIC.match(text) and not _THE_WHOLE.match(text) and not is_personal(text)


def is_lesson(question: str) -> bool:
    """Whether it asks to be taught, or for something to be made: a note that shares a word with it is an extra, never
    the whole answer."""
    text = _LEAD.sub("", _tidy(question))
    if is_personal(text) and is_advice(text):
        return False
    return is_general(text) and bool(_LESSON.match(text) or _MADE.match(text) or _SUM.match(text) or _HANDS_OVER.match(text))


_TOLD_OF = re.compile(r"^(?:tell (?:me|us) (?:more |all )?about|what(?:'s| is| do you know) about) (?:the|that|this)\b", re.IGNORECASE)


def is_told_of(question: str) -> bool:
    """"Tell me about the X": one thing pointed at, which is taught only when it is not the person's own."""
    return bool(_TOLD_OF.match(_LEAD.sub("", _tidy(question))))


def may_be_own(question: str) -> bool:
    """Whether a general-looking question may be about one thing of the person's ("how is the basil", "when is rent
    paid"): with no note on it the model must not guess."""
    text = _LEAD.sub("", _tidy(question))
    return not is_lesson(text) and bool(_ONE_THING.match(text) or _NAMED.match(text) or _WHEN_WHERE.match(text))


def the_things(question: str) -> list[set[str]]:
    """The stems of each thing a question points at with "the" ("the dentist appointment"), or names (a capital letter)."""
    text = _tidy(question).rstrip("?.! ")
    named = [subject_stems(part) for part in _THE_THING.findall(text)]
    return [stems for stems in named if stems]


#: What is asked of a thing, and says nothing of which thing: "when is rent paid" is about the rent.
_ASKED_OF_IT = frozenset(meaning.stem(w) for w in (
    "paid due live lives end start begin happen meet open close come go doing going take land leave arrive renew run out keep called located born die held time day date next"
).split())


def the_subject(question: str) -> set[str]:
    """The stems of what a when, where or which question is about, without what it asks of it."""
    return subject_stems(question) - _ASKED_OF_IT - _MEASURES


def names(question: str) -> set[str]:
    """The stems of the names in a question, its first word aside."""
    return subject_stems(" ".join(re.findall(r"(?<=\s)[A-Z][\w'-]+", _tidy(question))))


#: How a lesson opens: about how a thing works or what it is, and never where one thing is or when.
_LESSON = re.compile(
    r"^(?:teach|explain|define|describe|compare|contrast|solve|prove|derive|convert|outline|help|simplify|factori[sz]e|integrate|differentiate|calculate|evaluate|debug|refactor|implement"
    r"|why\b|how (?:do|does|did|can|could|should|would) (?:(?:i|we|you|people|an?|\w+s) )?(?!.*\bthe \w+[?.! ]*$)|(?:what|who)(?:'s| is| are) (?:an? )"
    r"|(?:tell|show|walk|talk) (?:me|us) (?:how|why|through|about)|i (?:want|need|like|don't|dont|do not|can't|cannot)"
    r"|(?:the )?(?:main |key )?(?:difference|differences|similarities) between|pros and cons|(?:dis)?advantages|(?:the )?(?:meaning|definition|history|causes|origin|formula|symptoms|benefits|rules|etymology) (?:of|for)"
    r"|(?:synonyms|antonyms|rhymes|tips|ideas|advice|steps|examples|ways) (?:for|of|on|to|about|with)|what does \w+ mean"
    rf"|{_BEST_WAY})\b",
    re.IGNORECASE,
)
#: "Whose birthday is next", "who has the next birthday": a turn among the person's own people, never "whose theory is relativity".
_WHEN_WHERE = re.compile(r"^(?:when|where|what (?:time|day|date)|which)\b|^whose [\w-]+ (?:is|are|was) (?:it|next|first|last|due|coming|in|on)\b|^who(?:'s| is| has| gets) (?:the )?next\b|^\w+(?:'s| is| are| does) \w+'s\b", re.IGNORECASE)
#: "The dentist appointment", up to the word that ends the naming.
_THE_THING = re.compile(
    r"\b(?:the|that|this|my|our) ((?:(?!(?:of|in|on|at|for|to|from|with|by|be|is|are|was|were|go|going|do|doing|need|needs|get|and|or|should|due|booked|paid)\b)[\w'-]+ ?){1,3})",
    re.IGNORECASE,
)

#: "What does Dana like": what one named person likes, wants or said is in the notes or nowhere.
_NAMED = re.compile(
    r"^(?:what|where|when|who|why|how) (?:does|did|is|was|has|will) \w+ (?:\w+ )?(?:like|love|hate|want|need|say|said|think|prefer|live|work|eat|drink|owe|coming|arriving|staying|allergic)\b",
    re.IGNORECASE,
)


def needs_today(question: str) -> bool:
    """Whether the answer changes with the day, so the web is asked and not the model's memory."""
    return bool(_FRESH.search(_tidy(question)))


def offered(question: str) -> str:
    """The question as the one press under a notes-only miss asks it of the model."""
    return f"{_tidy(question).rstrip('?.! ')}, {FROM_KNOWLEDGE}"


#: What comes from somewhere: a verb of getting or being, with at most "that" after it.
_WHERE_FROM = re.compile(r"\b(?:get|gets|got|getting|learn\w*|comes?|came|coming|takes?|taken|took|is|was|are|were|be|know|knew)(?: (?:that|this|it|these|those|all))*$", re.I)


def sent_on(question: str) -> str:
    """The question a turn sends on to the model's own knowledge, or "" for any other turn."""
    text = _tidy(question).rstrip("?.! ")
    head = text[: -len(FROM_KNOWLEDGE)].rstrip() if text.lower().endswith(FROM_KNOWLEDGE) else ""
    #: "Did you get that from general knowledge?" asks where something came from; the offered question has a comma.
    return "" if _WHERE_FROM.search(head) else head.rstrip(" ,")


def without_marks(answer: str) -> str:
    """An answer without the app's line on where it is from."""
    for mark in (*MARKS, NOT_SAID):
        answer = answer.replace(mark, "")
    return answer.strip()


def mark_for(question: str) -> str:
    """The line under an answer that used no note at all."""
    if is_made(question):
        return WRITTEN
    return A_GUESS if may_be_own(question) else NOT_FROM_NOTES


def asks_more_than_chat(question: str) -> bool:
    """Whether a line that reads as small talk asks for something ("tell me a joke about cats", "I can't sleep, any tips?")."""
    text = _tidy(question)
    return is_general(text) and (is_made(text) or bool(_THEN_ASKS.search(text)) or bool(_METHOD.match(text)) or is_advice(text))


#: "How do you work it out", "how do you get 36": a method, not a "how are you".
_METHOD = re.compile(r"^how (?:do|did|would|can) (?:you|i|we) (?:work .*\bout\b|(?:get|solve|calculate) .*\d)", re.IGNORECASE)


def is_made(question: str) -> bool:
    """Whether the turn asks for words to be made or reworked, and not for something to be known."""
    return bool(_MADE.match(_LEAD.sub("", _tidy(question))))


_A_THING = re.compile(r"^what(?:'s| is| are) an? \w", re.IGNORECASE)


def asks_what_a_thing_is(question: str) -> bool:
    """"What is a linked list": a meaning asked for."""
    return is_general(question) and bool(_A_THING.match(_tidy(question)))


def is_work(question: str) -> bool:
    """Whether the turn is work to do on the spot (words to make, a sum, something handed over), which no search answers."""
    text = _LEAD.sub("", _tidy(question))
    return is_made(question) or asks_help_with_work(question) or is_general(question) and bool(_SUM.match(text) or _HANDS_OVER.match(text))


_MADE = re.compile(
    r"^(?:help (?:me|us) (?:to )?)?(?:write|compose|draft|invent|translate|proofread|rewrite|rephrase|reword|paraphrase|correct|fix|improve|make|create|plan|brainstorm|act as|pretend|suggest|tell (?:me|us) an? (?:\w+ )?(?:joke|story|riddle|poem)|give (?:me|us) an? (?:\w+ )?(?:haiku|poem|joke|story|riddle|limerick)|give (?:me|us) (?:\w+ ){0,2}(?:ideas|suggestions|names))\b",
    re.IGNORECASE,
)


def asks_example(question: str) -> bool:
    """"Show me an example", "for example?": a turn that names no subject but the one before it."""
    return bool(_EXAMPLE.match(_tidy(question)))


#: A turn that only points at the answer before it ("explain it more simply", "why", "another one").
_POINTS_BACK = re.compile(
    r"\b(?:why|how so|how come|go on|continue|keep going|again|another|more|simpl\w+|shorter|longer|details?|elaborate|expand|explain|clarify|rephrase|reword|exactly|else|one|ones|needed)\b",
    re.IGNORECASE,
)


#: What a short follow-on asks of the thing just talked about ("and how much was that", "where do they live", "who is paying").
_SLOTS = frozenset(meaning.stem(w) for w in (
    "time day date place address price cost costs colour size number room conditions condition reason name phone email result next happens happen happened paying pay paid "
    "due back live lives staying start starts finish end ends open called old big far left else exactly needed though there coming long soon late early"
).split())
_FOLLOW_WORDS = 7
#: "What can you do" is about the app, not the last answer.
_YOU = re.compile(r"\byou\b", re.IGNORECASE)


def _asks_a_slot(text: str) -> bool:
    """Whether a short question names nothing of its own but the fact it wants."""
    if len(text.split()) > _FOLLOW_WORDS or not _ASKS_ON.match(text) or _PERSONAL.search(text) or _NOTEBOOK.search(text) or _NEAR_NOW.search(text):
        return False
    return not _YOU.search(text) and subject_stems(text) <= _SLOTS


_ASKS_ON = re.compile(r"^(?:(?:and|but|so|ok|okay)[, ]+)*(?:(?:for|with|at|by|from|to|in) )?(?:what|who|whom|whose|when|where|why|which|how|any|is|are|was|were|did|does|do)\b", re.IGNORECASE)


def _names_nothing(text: str) -> bool:
    """Whether a turn has no subject of its own: an example asked for, one more part of the last answer, or "why is that"."""
    return asks_example(text) or _asks_a_slot(text) or bool(_POINTS_BACK.search(text)) and not subject_stems(text) and not is_personal(text)


def leans_on(question: str, history: list[dict] | None) -> str:
    """The question a turn with no subject of its own leans on: the last one asked that names one, or ""."""
    if not _names_nothing(_tidy(question)):
        return ""
    asked = (str((t or {}).get("question") or "").strip() for t in reversed(history or []))
    return next((q for q in asked if q and not asks_example(q) and not _asks_a_slot(q) and (subject_stems(q) or not _POINTS_BACK.search(q))), "")
