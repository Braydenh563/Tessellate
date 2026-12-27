"""Whether a question asks after one particular thing of somebody's life: what the plumber charged, when the lease ends,
who has a key.

No model knows that, and a small one answers all the same: asked with no note found, 28 of 40 such questions went to
it as general knowledge (L-chat-7738, measured 2026-12-26 on questions written by someone who had not seen this file).
So those shapes stay with the notes, where "nothing in your notes" is the honest answer. What is taught keeps its own
marks: a public name ("the Roman Empire"), a kind of thing ("a blue whale", "tides"), "why" and "how do".
"""

from __future__ import annotations

import re

from tessellate.core.lazyre import lazy_compile

#: Things everyone shares. One of these in a question makes it a question about the world.
_WORLD = lazy_compile(
    r"\b(?:world|wars?|ww(?:1|2|i|ii)|rome|soviet|ussr|revolution|empire|dynasty|centur(?:y|ies)|ancient|medieval|prehistoric|romans?|greeks?|egyptians?|vikings?|aztecs?|incas?|mayans?"
    r"|saxons?|normans?|tudors?|victorians?|pharaohs?|dinosaurs?|humans?|people|humanity|scientists?|animals?|presidents?|prime minister|parliament"
    r"|nobel|olympics?|world cup|planets?|moon|sun|sky|stars?|earth|mars|venus|jupiter|saturn|universe|galax(?:y|ies)|big bang|oceans?|atlantic|pacific"
    r"|equator|continents?|countr(?:y|ies)|capital (?:city )?of|enlightenment|renaissance|reformation|plague|black death|great depression|berlin wall|titanic|internet"
    r"|einstein|newton|darwin|shakespeare|mozart|beethoven|napoleon|hitler|churchill|cleopatra|caesar|gandhi|da vinci|picasso|galileo|tesla"
    r"|christmas|easter|ramadan|diwali|hanukkah|bible|quran)\b",
    re.IGNORECASE,
)
#: A deed that names its own answer, whoever did it.
_FAMOUS_DEED = lazy_compile(
    r"^(?:who|which \w+) (?:first )?(?:wrote|invented|discovered|painted|composed|founded|directed|sang|sings|assassinated|formulated|designed the)\b"
    r"|\b(?:invented|discovered|founded|abolished|go extinct|become extinct|became extinct|happened in \d{3,4}|used for|made (?:of|from)|best (?:time|way|place) to)\b"
    r"|^who (?:has |have )?(?:saved|scored|won|sold) the most\b|^whose (?:theory|law|invention|discovery|painting|poem|novel|symphony) ",
    re.IGNORECASE,
)
#: "Newton's second law", "Moore's law": a name owned by what it named.
_NAMED_AFTER = lazy_compile(r"\b[a-z]+'s? (?:\w+ )?(?:laws?|theorem|paradox|disease|syndrome|principle|equation|rule|constant|theory|razor|triangle|method|test|cube)\b", re.IGNORECASE)
_TITLED = r"(?:Dr|Mr|Mrs|Ms|Miss|Prof|Aunt|Auntie|Uncle|St)\b"
#: Two capitals together after the first word: "Marie Curie", "Great Fire of London", "Pride and Prejudice".
_PUBLIC_NAME = lazy_compile(rf"(?<=\s)(?!{_TITLED})[A-Z][a-z]+ (?:(?:of|and|the|de|van|von) )*[A-Z][a-z]+\b(?!')")
#: Somebody the person deals with. "A plumber" is the trade; "the plumber" and "mum" are theirs.
_THEIRS = lazy_compile(
    r"(?<!\ban )(?<!\ba )\b(?:mums?|moms?|dads?|gran|grans|grandmas?|grandads?|grandpas?|nan|nans|aunt|auntie|uncle|sister|brother|wife|husband|partner|boss|landlord|landlady"
    r"|neighbours?|neighbors?|plumber|electrician|dentist|doctor|gp|optician|vet|physio|builder|roofer|gardener|cleaner|childminder|mechanic|garage|surveyor"
    r"|solicitor|accountant|estate agent|he|she|his|her|him|(?:mrs?|ms|miss|dr) [a-z]+|kids|school|nursery|bloods)\b",
    re.IGNORECASE,
)
#: Facts kept about one's own things. "A password" is explained; "the password" is looked up.
_KEPT = (
    r"(?:phone|mobile|telephone|numbers?|codes?|passwords?|paswords?|passcode|pin|postcode|address|e-?mail|log ?in|username|birthdays?|anniversary|appointments?|appts?"
    r"|bookings?|reservation|interview|wedding|party|meeting|lease|rent|mortgage|contract|membership|subscription|insurance|salary|wages?|bills?|invoice|quote"
    r"|deposit|balance|budget|deadline|reference|reg|registration|keys?|parcel|rota|shift|bin day|mot|council tax|certificates?|tickets?|flights?)"
)
_ITS_KEPT = lazy_compile(rf"\b(?:the|this|that|[a-z]+'s|[a-z]+s') (?:\w+ ){{0,2}}{_KEPT}\b", re.IGNORECASE)
_ANY_KEPT = lazy_compile(rf"(?<!\ba )(?<!\ban )\b{_KEPT}\b", re.IGNORECASE)
#: One thing and not a kind of it: "the boiler", "Tom's bike".
_ONE_THING = lazy_compile(r"\b(?:the|this|that|these|those)\b|(?<!it)(?<!let)'s\b", re.IGNORECASE)
#: A lone name doing something: "does Tom want", "is Raj", "can't Nia eat". A tool or a language is not asked what it wants.
_NAMED = lazy_compile(r"\b(?i:did|does|is|was|has|had|will|can|cannot|can't|cant|should|would|for|from|to|with|by|else) (?!(?:I|Dr)\b)[A-Z][a-z]+(?:'s)?\b|\bof [A-Z][a-z]+'s\b|\bDr [A-Z]", 0)
_PERSON_VERB = (
    r"\b(?:says?|said|think|want(?:s|ed)?|need|owes?|owed|eat|drink|like|prefer|recommend(?:ed)?|suggest(?:ed)?|quoted?|charged?|offer(?:ed)?|promised?|borrow(?:ed)?|lend|lent"
    r"|bring|pay|paid|live|work|arrive|visit(?:ing)?|coming|staying|going|upset|unhappy|annoyed|cross|worried|allergic|free|due|back)\b"
)
_TEACHES = lazy_compile(r"^(?:why (?!did|was|were|has|had)|how (?:do|does|to|can|could|should|would|is|are) (?!much|many))", re.IGNORECASE)
_AMOUNT = lazy_compile(r"^how (?:much|many|long|big|large|far|old|tall|high|heavy|wide|deep|often|fast)\b", re.IGNORECASE)
_PRICED = lazy_compile(r"^how much (?:is|are|was|were|did) (?!\d)|\bcost\b", re.IGNORECASE)
_PAST = lazy_compile(r"^\w+(?: \w+)? (?:did|was|were|has|had)\b|^who (?!is |are )\w+ed\b", re.IGNORECASE)
_LOOKED_UP = lazy_compile(r"^what (?:(?:is|are) (?:in|on|at|under|behind|due|left|planned|booked|next|happening)\b(?! an?\b)|needs?\b|(?:size|colou?r|brand|make|model) \w+ for (?!an? )|time (?:is|are|do|does) (?!it\b))|\b(?:until|till|left|due|owes?|unhappy about|the latest (?:on|with|about)|the new (?!york|zealand|testament|deal|year)|start again)\b|\bnow$|^when (?:is|are) .+ (?:visiting|coming|arriving|leaving|moving|landing)\b|\bdid \w+ (?:say|tell|give|ask|want|mention)\b|^what is (?:the|\w+'s) .+ called$", re.IGNORECASE)
#: "Compare the two runs", "both quotes": the ones they have.
_OF_THEIRS = lazy_compile(r"^(?:compare|contrast)\b.*\b(?:both|those|these|them|the (?:two|three|last|latest))\b", re.IGNORECASE)
#: "How long can leftovers stay in the fridge": what may be done, whoever asks.
_MAY = lazy_compile(r"^how (?:much|many|long|often|far|hot) (?:can|should|could) (?!i\b|we\b)", re.IGNORECASE)
#: "How long does it take to fly from London to Tokyo": the same for anyone.
_FOR_ANYONE = lazy_compile(r"^how (?:long|much) (?:does|do|would|will) it (?:take|cost) to\b", re.IGNORECASE)
_WHICH_ONE = lazy_compile(r"^(?:when|where|who|whose|which)\b", re.IGNORECASE)
#: "Where do mangoes come from", "which is faster", "who are the Beatles": asked of a kind.
_OF_A_KIND = lazy_compile(r"^(?:(?:when|where) (?:do|does|can|should|are|is) (?:an? |most |all )?(?!the\b)[a-z]+\b|which (?:is|are)\b|which \w+ (?:has|have|is|are) the \w+(?:st|most)\b)", re.IGNORECASE)
_WH = lazy_compile(r"^(what|where|who|when|how|why)(?:'?s|'re) ", re.IGNORECASE)


#: What stays theirs beside a word of the world: "the internet password", "who is coming for Christmas", "lunch at Sam's".
_AT_HOME = lazy_compile(
    r"\b(?:pass ?words?|passcode|pin)$|\b(?:is|are) coming (?:for|to|over|at)\b|\bat (?!st\b)[a-z]+'s\b"
    r"|^(?:where|what) (?:is|are|did) the .*\b(?:box(?:es)?|decorations|tree|presents?|lights|service cost)$", re.IGNORECASE
)


def _of_the_world(text: str) -> bool:
    """A thing of the wide world: a country's, a famous person's deed, or something named after one."""
    return bool(_WORLD.search(text) or _FAMOUS_DEED.search(text) or _NAMED_AFTER.search(text))


def _of_a_life(text: str) -> bool:
    """A thing somebody's, dear, priced, kept or gone by, that no reference book holds."""
    return any(shape.search(text) for shape in (_OF_THEIRS, _LOOKED_UP, _PRICED, _ITS_KEPT)) or bool(_PAST.match(text))


def asks_one_thing(question: str) -> bool:
    """Whether `question` (its lead-in off, its spaces single) asks after one thing of the person's own life."""
    text = _WH.sub(lambda m: f"{m[1]} is ", question).rstrip("?.! ")
    if _of_the_world(text) and not _AT_HOME.search(text):
        return False
    theirs, named = bool(_THEIRS.search(text)), bool(_NAMED.search(text))
    if _FOR_ANYONE.match(text):
        return theirs
    does = bool(re.search(_PERSON_VERB, text, re.IGNORECASE))
    if theirs and does or not does and _PUBLIC_NAME.search(text):
        return does
    if _TEACHES.match(text) and not _OF_THEIRS.search(text):
        return theirs and not _ONE_THING.search(text) or named and does
    if _of_a_life(text):
        return True
    return _asks_which(text, theirs, named)


def _asks_which(text: str, theirs: bool, named: bool) -> bool:
    """The rest of `asks_one_thing`: how much, yes or no, which one it is, of what sort, or of a thing named as somebody's."""
    if _MAY.match(text) and not theirs:
        return named
    one = theirs or named or bool(_ONE_THING.search(text))
    if _AMOUNT.match(text) or re.match(r"(?:is|are|was|were|do|does|did|has|have|can|could|should|would|will)\b", text, re.IGNORECASE):
        return one or bool(_ANY_KEPT.search(text))
    if _WHICH_ONE.match(text):
        return one or not _OF_A_KIND.match(text) or bool(_ANY_KEPT.search(text))
    if re.match(r"what (?!is\b|are\b|causes?\b|makes?\b|happens?\b|happened\b)\w+", text, re.IGNORECASE):
        return one
    return theirs or named
