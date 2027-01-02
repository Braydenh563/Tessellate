"""A guess about how something will turn out: "I reckon this takes 5 weeks", "wouldn't be surprised if Tom quits by June".

`ai/promises_read.py` hands each sentence here; Promises asks, once its day has passed, how it turned out. A guess is
read by its shape, not by one word in it:

- **who holds it**: the writer. "Sam reckons", "the forecast says" and a quoted line are somebody else's;
- **how sure**: a stance ("I doubt", "70%", "a tenner says", "no way", ", mark my words"), found by what kind of phrase
  it is, and split from
- **the claim**: about what has not happened and is not the writer's own to decide. "I think I'll have soup" is a plan,
  "I think it was Tuesday" and "I think he is lovely" are not about what is to come;
- **when it can be marked** (`ai/promises_guess_when.py`): a day named or implied. With neither, a guess that says what
  it is about is asked after a season; one that does not ("she'll like it") would mean nothing by then.

A flat statement ("the roof won't last the winter") has no stance, so it is held to more: somebody or something else's
doing, still ahead, with a time to it. Errs on the side of saying nothing, like `ai/promises_doubt.py`.
"""

from __future__ import annotations

import re
from datetime import date, datetime, timedelta

from tessellate.ai import promises_guess_when
from tessellate.core import calendar_words

#: How long after it was written a guess that names no day is asked about.
UNDATED = timedelta(days=90)


def _rx(pattern: str) -> re.Pattern[str]:
    return re.compile(pattern)


# -- plain words ----------------------------------------------------------------

#: One spelling for each small word, so what follows reads one: "I'll" and "itll" are "i 'll" and "it 'll".
_SPELT = [
    (_rx(pattern), put)
    for pattern, put in (
        (r"[’‘`]", "'"),
        (r"[“”]", '"'),
        (r"\b(it|that|they|you|there|who)ll\b", r"\1 'll"),
        (r"\bim\b", "i 'm"),
        (r"\b(won|don|can|isn|aren|doesn|didn|wouldn|shouldn|couldn|ain|wasn|haven|hasn)t\b", r"\1't"),
        (r"\bcannot\b", "can't"),
        (r"\b(?:going to|gonna|gunna)\b(?! (?:the|a|an|my|bed|work|school|town)\b)", "gonna"),
        (r"\bwill not\b", "won't"),
        (r"\b(?:is not|'s not|ain't)\b", " isn't"),
        (r"\b(?:are not|'re not)\b", " aren't"),
        (r"\bdef(?:fo|initely|inately|initly)?\b", "definitely"),
        (r"\bprob(?:s|ly|ably|aly)?\b", "probably"),
        (r"(?<=[a-z])'(ll|re|ve|d|m|s)\b", r" '\1"),
        (r"(?<=\d) ?(?:percent|per cent|pc)\b", "%"),
        (r"\b(?:like|than|whatever|despite what|not what|what) (?:the |my )?\w+(?: 's)?(?: \w+)? (?:says?|claims?|said|predicted|quoted|thinks?|reckons?|"
            r"expects?)\b", ""),
        (r",? ?\b(?:if i 'm (?:being )?honest|to be (?:fair|honest)|in all honesty)\b", ""),
        #: "Macca reckons not, but I reckon it does": the writer's own half.
        (r"^.*\b(?:reckons?|says?|thinks?)\b.*? but (?=i (?:reckon|think|bet|say)\b)", ""),
        (r"\s+", " "),
    )
]


def _plain(text: str) -> str:
    text = text.lower()
    for pattern, put in _SPELT:
        text = pattern.sub(put, text)
    return text.strip()


# -- the stance -----------------------------------------------------------------

_OPEN = (
    r"(?:^|(?<=[,;:.(] )|(?<=- )|\b(?:and|but|so|though|because|that) )"
    r"(?:(?:and|but|so|ok|okay|well|right|probably|somehow|yeah|yep|nah|anyway|still|also|though|tbh|ngl|lol|honestly|frankly|personally|sadly|now|then|"
    r"oh|man|god|mum|dad|deep down|for what it 's worth|fwiw|between us),? )*"
)
_ADV = (
    r"(?:(?:probably|definitely|also|just|then|still|really|so|totally|absolutely|quite|fully|pretty|much|fairly|very|kinda|kind of|sort of|half|"
    r"reasonably|almost|nearly|certainly|honestly|never|actually|only|all|both|easily|surely|soon|eventually|quietly|genuinely|finally|most|"
    r"likely|100%|would|do|did|even|more|rather|strongly|deeply|properly|mostly) )*"
)
_I = r"(?:(?:i|we|me and \w+)(?: (?:'d|'m|'re|'ve|'ll|will|am|are))?|(?:'d|'m)) "
_SURE = r"(?:sure|certain|confident|convinced|positive|adamant|optimistic|pessimistic|doubtful|sceptical|skeptical|resigned to|worried|afraid)"
_AMAZED = r"(?:amazed|surprised|shocked|astonished|stunned|gobsmacked|astounded|staggered|disappointed)"
_HUNCH = (
    r"(?:bet|guess|prediction|hunch|estimate|money|gut|knee|bones|nose|read|feeling|instinct|sense|suspicion|theory|forecast|call|tip|reckoning|"
    r"expectation|inkling|"
    r"vibe|take|pick|prophecy|premonition|two cents|best guess)"
)
_FEW = r"(?:[\w'-]+ ){0,3}?"
_SUM = r"(?:[£$€] ?\d+|\d+|a|one|two|five|ten|twenty|fifty)"

#: Each opens a clause and leaves the claim after it.
_LEADS = (
    #: "I reckon", "we fully expect", "reckon", "pretty sure".
    rf"(?:{_I})?{_ADV}(?:reckon(?:ing)?|think(?:ing)?|guess(?:ing)?|suspect(?:ing)?|expect(?:ing)?|imagine|doubt|estimat(?:e|ing)|figure|"
    r"bet(?:ting)?|wager|predict(?:ing)?|fancy|fear|foresee|envisage|anticipat(?:e|ing)|sens(?:e|ing)|bracing for)\b(?! (?:myself|better|nothing|of|"
    r"about|up|from|(?:[£$€] ?)?\d+ on|[£$€] ?\d+)\b)(?! ?[£$€])",
    rf"(?:{_I})?{_ADV}(?:not (?!sure|certain|worried|afraid))?{_ADV}{_SURE}\b(?!,)(?! (?:with|of|in|about|to)\b)",
    r"i (?:'ll|will) eat my (?:hat|\w+)(?= if\b)(?: if)?",
    rf"{_I}(?:leaning towards|inclined to|starting to|beginning to|tempted to|willing to|prepared to)(?: (?:think(?:ing)?|bet|say|believe|suspect))?\b",
    rf"{_I}(?:just )?(?:say(?: more like)?|call(?:ing)? it|call(?:ing)?|go(?:ing)? (?:for|with)|put(?:ting)? (?:it|money|our \w+|my \w+|the \w+)|"
    rf"lay (?:odds|money)|bet)\b",
    rf"{_I}{_ADV}know\b(?= (?:it|he|she|they|this|that) (?:'ll|will|won't|(?:'s |is |are |'re )?gonna)\b)",
    r"(?:there )?(?:isn't|not) an? (?:\w+ ){1,3}?(?:in hell 's )?chance\b(?: that)?",
    rf"(?:{_I})?(?:don't|can't|can|couldn't|could|do not|not) {_ADV}(?:see|think|expect(?:ing)?|imagine|reckon|fancy|believe|picture|rate|bet on|hear)\b",
    rf"(?:{_I})?(?:wouldn't|shouldn't) (?:{_ADV}be (?:\w+ )?{_AMAZED}|(?:surprise|shock|amaze) (?:me|us)|bet (?:on|against)|put it past|rule out|"
    rf"say no to)\b(?: (?:if|that|when|to see))?",
    rf"(?:(?:i|we) )?(?:'d|'ll|will|would) be (?:\w+ )?(?:{_AMAZED}|lucky)\b(?: (?:if|that|when|to|not to))?",
    r"(?:it )?(?:'d|would|wouldn't) (?:not )?(?:surprise|shock|amaze) me\b(?: (?:if|that|to see))?",
    r"shouldn't wonder(?: if)?\b",
    rf"(?:{_I})?not holding (?:my|our) breath\b",
    r"(?:i )?swear(?: (?:down|to god))?\b",
    rf"(?:{_I})?(?:have|got|had|get)? ?(?:'ve )?(?:got )?(?:a|this|an|the|every|no) {_FEW}(?:feeling|hunch|suspicion|inkling|sense|vibe|doubt|"
    rf"confidence)\b",
    rf"(?:{_I})?(?:got )?{_SUM} (?:quid|pounds|bucks|dollars|euros|tenner|fiver) (?:says?|that|on)\b",
    rf"(?:a )?(?:tenner|fiver|{_SUM}|{_SUM} (?:quid|pounds|bucks|dollars|euros)) says\b",
    rf"(?:(?:my|our) (?:(?:honest|own|gut|best|only|big|other|early|first|safest|wild|current|cynical|\w+est) )?|"
    rf"(?:the )?(?:smart )?(?=money)){_HUNCH}(?: feeling)?(?:,| (?:is(?! better)|'s|says?|tells me|on)(?: (?:on|that))?|:)",
    r"(?:just )?(?:a )?(?:bet|gut|hunch|prediction|best guess|guess|estimate(?=:)|forecast(?=:))(?: (?:feeling|says?|"
    r"tells me))?(?: is)?:?(?= )(?! (?:slip|on|of|from|for|is)\b)(?! ?[£$€])",
    r"something (?:tells me|says)\b",
    r"if (?:i|you) (?:had to|have to|ask me|were to|was to)(?: \w+)*?(?= ?,)",
    r"(?:the )?(?:odds|chances?)(?: are| is|:| on| of| that)\b",
    rf"(?:{_I})?{_ADV}(?:somewhere around |about |around |roughly |maybe |only |an? |i 'd say (?:there 's )?(?:about )?(?:an? )?)?(?:\d+ ?%|"
    rf"\d+[/-]\d+|\d+ (?:to|in) (?:\d+|one)|(?:one|ten|two|three|five|twenty) (?:to|in) (?:one|two|three|four|five|ten))"
    r"(?: (?:sure|certain|confident|positive|convinced|chance|odds|likely))?\b",
    r"(?:it 's |that 's )?(?:a )?(?:safe bet|dead cert|good chance|fair chance|decent chance|slim chance|strong chance|outside chance|matter of time)\b",
    r"(?:there 's |there is )?(?:a |an )?(?:no way|slim chance|not a doubt(?: in my (?:head|mind))?|no chance|zero chance|not a chance|fat chance|"
    r"every chance|little chance|a \w+ chance|a chance)(?: in hell| on earth)?(?: that| of)?\b(?! (?:am|to) )",
    r"(?:it 's |it is )?(?:highly |very |most |quite |more than )?(?:likely|unlikely|doubtful|inevitable|guaranteed|certain)(?: that)?\b",
    r"(?:surely|realistically|no doubt|doubtless|inevitably|undoubtedly|in all likelihood|in all probability|odds[- ]on|dollars to doughnuts|"
    r"sooner or later|chances are|at this rate|at this pace|"
    r"on (?:current|this|that|recent) \w+|the way (?:\w+ ){1,3}(?:'s|is|are|'re|'ve|has|have) (?:been )?\w+(?: up)?|knowing \w+(?: \w+)?|"
    r"mark my words|calling it(?: now)?|hot take|prediction|you watch|just watch|watch(?= (?:it|him|her|them|this|the)\b))\b",
    r"(?:it |this |that )?(?:looks?|feels?|seems?|smells?|shaping up|sounds?)(?: to me)? (?:like|as if|as though)\b",
    rf"(?:{_I})?bet you (?:anything|\w+ (?:quid|bucks|dollars|pounds)|a \w+)\b",
    r"(?:i|we) (?:'ll )?give (?:it|him|her|them|that|this|the \w+(?: \w+)?|\w+)\b",
    r"(?:give it|come) (?=(?:a |an |\d|one|two|three|four|five|six|another))",
)
#: Where the first of them starts, in one pass; most sentences hold none.
_LEAD = _rx(f"{_OPEN}(?:{'|'.join(_LEADS)})")
_EACH = [_rx(_OPEN + lead) for lead in _LEADS]

#: After the claim: ", I reckon", ", mark my words", ", 80% sure".
_TRAILS = _rx(
    rf"(?:(?:,|\.| -|\b) ?(?:{_I}{_ADV}(?:reckon|think|guess|suspect|expect|imagine|bet|say|fear|predict|hazard|wager|know it)|"
    r"(?<!you )(?:i )?(?:can |could )?(?:just )?(?:feel|know|smell|sense) it(?: in .*)?|mark (?:my words|it)|you (?:just )?(?:watch|wait)(?: and see)?|"
    r"you 'll see|(?<!to )(?<!and )(?<!or )(?:just )?(?:watch|wait and see)|"
    r"calling it(?: now)?|no doubt(?: about it)?|no question|no contest|not a chance|no chance|give it time|count on it|guaranteed|nailed on|obviously|"
    r"surely|easily|comfortably|"
    r"bet you (?:anything|a \w+|\w+ \w+)|sure of it|trust me|not even close|probably|most likely|likely|for sure|if i know \w+|if you ask me|by a mile|"
    r"unless i 'm (?:very |much |very much )?mistaken|(?:pretty |fairly |almost |quite |about )?(?:\d+ ?% )?(?:sure|certain|confident)|\d+ ?%(?: \w+)?|"
    r"is my (?:guess|bet|prediction|hunch|feeling)|my (?:guess|bet|prediction)|at (?:the )?(?:very )?(?:earliest|best|least|most|worst)|tops|minimum|"
    r"max|or so)[\s.!)]*$)"
)
#: Inside it: "will probably", "is bound to".
_WITHIN = _rx(
    r"\b(?:probably|likely|surely|doubtless|no doubt|almost certainly|certainly|definitely|totally|absolutely|bound to|sure to|certain to|destined|"
    r"doomed|odds[- ]on|set to|inevitably|eventually|"
    r"sooner or later|one of these days|one day|easily|never gonna|never|nobody|no one|100%|\d+ ?%|might just|could well|may well|might well|"
    r"could easily|has to be|must be)\b"
)

# -- the claim ------------------------------------------------------------------

_WILL = r"(?:'ll|will|won't|shall|gonna|(?:un)?likely to|bound to|(?:sure|certain|doomed|destined|guaranteed|about) to)"
#: "This should take a fortnight", never of the writer: "we should go" is advice.
_SHOULD = _rx(rf"(?:^|\b)(?!(?:i|we|you|they|he|she|people|everyone|someone) )(?:^|[\w'%-]+ )(?:should|ought to) {_ADV}(?!have\b)(?:be|take|last|"
    rf"cost|need|get|come|arrive|land|finish|have|hold|fit|do|go|make|see|clear|sell|pass|turn|settle|run|end)\b")
_BE = r"(?:'s|'re|'m|is|are|am|was|isn't|aren't)"
#: The subject and what comes between it and the verb.
_FUTURE = _rx(rf"(?:^|(?P<who>[\w'%£$€<>-]+) )(?:{_BE} )?{_ADV}(?:not |never )?{_WILL}\b(?P<then>(?: [\w'-]+){{0,4}})")
#: "Isn't coming back", "are never fixing that", "he's leaving": what is under way or arranged.
_GOING = _rx(rf"(?:^|(?P<who>[\w'-]+) ){_BE} (?P<not>{_ADV}(?:not |never )?)(?P<verb>[a-z]+ing)\b")
#: Under way, and only ever said as a forecast.
_TURN = _rx(rf"\b(?!(?:i|you)\b)\w+ {_BE} {_ADV}(?:(?:going) (?:under|bust|downhill|to the dogs|down(?=$|[.!,]| this| next| by))|(?:coming) (?:early|"
    rf"late)|(?:ending|going) (?:badly|well)|falling apart|in for an?|in for another)(?!\w)|\b(?:has|have|got) [\w ]{1,20} left in (?:it|him|her|them)\b")
#: What comes over somebody, however much they say "I will".
_BEFALLS = frozenset(
    "be need lose miss hear regret forget run end fail struggle come find know love hate enjoy like win pass scrape owe feel cry sleep survive wish wake still "
    "break fall wind look laugh remember die land last beat notice crash outgrow burn never hit reach manage drown sound drop sink melt freeze choke "
    "bomb flunk ace "
    "finish get wake outlive overrun blow squeeze barely all both only look sell earn clear settle exceed sulk fluff grow want crack loathe adore "
    "have do see take make spend stay pay".split()
)
_WON = frozenset({"getting", "winning", "finishing", "making", "seeing"})
_LOST = frozenset({"losing", "failing", "missing"})
#: "He's leaving", said with doubt, is a guess; said flat, it is news.
_TURNING = frozenset(
    "getting losing leaving coming closing quitting moving winning going selling breaking failing slipping dying falling heading".split()
)
#: What somebody decides, even with a word that could befall them: "I'll be there", "we'll get the train".
_DECIDES = _rx(r"^(?:be (?:there|home|at|in|on|back|bringing|taking|going|doing|making|having|using|asking|working|off|out(?! of)|painting|"
    r"\w+ing)\b|get (?:round|around) to|get (?:the (?:train|bus|tube|taxi|car|shopping|paint|early|late)|some|my|to (?:it|that|bed|the)|them|on|up)\b|"
    r"come (?:back|over|round|along|with|home|to (?:the|your))\b|look (?:at|for|into|after)\b|find\b|need (?:to|a|some|the)\b|run (?:it|the|a)\b|"
    r"sleep\b|sell\b|drop (?:it|the|off|by|in)\b|want\b|have (?!to |no |\w+ed\b|caught|gone|\d|changed|done|had|lost|finished|run|given|enough|folded|"
    r"forgotten|a hard|a baby|the \w+ (?:done|by|before|in))|do\b|see (?:you|if|the|about)\b|take (?:the|it|a|my|her|him|them)\b|"
    r"make (?!it\b|(?:a |any |much |no )?(?:money|profit|loss|difference)\b|the (?:final|cut|playoffs|train|bus|flight|deadline)\b)|spend\b|stay\b|pay\b)")
_COPULA = _rx(r"(?<!\w)(?:is|are|'s|'re|am|'m|has|have|'ve|isn't|aren't|means?|seems?|likes?|(?<!in )loves?|knows?|deserves?|smells?|tastes?|looks?)\b")
#: What it lacks now, whenever it is to be put right: "I think the budget needs another look before the board".
_WANTING = _rx(r"\b(?:needs?|wants?|requires?|lacks?|could do with)\b")
#: "He read", "it cost": no "s" on a verb that is the same in the past.
_PAST = _rx(
    r"(?<!let )(?<!make )\b(?:he|she|it) (?:n?ever )?(?:read|cost|put|cut|let|set|hit|quit|shut|hurt|bet|split|spread)\b|"
    r"(?<!\w)(?:was|were|did|didn't|had|went|got|came|thought|knew|left|made|said|told|took|saw|sent|gave|lost|won(?!')|failed|worked|liked|cost me|"
    r"paid|felt|forgot|knew|kept|ended|ate|spent|wasn't|weren't|closed|opened|would|'d|yesterday|last (?:week|month|year|night|time)|ago)\b"
)
_OWN = frozenset({"i", "we"})
_VERBS_S = _rx(r"\b(?!(?:this|his|its|yes|us|always|perhaps|as|ours|hers|theirs|weeks|days|months|years|thus|plus|less|across)\b)[a-z]{2,}[^s\W]s\b")

#: The words a guess can open on, as their first letters: "surpris", "surprised". A few are patterns.
_CUE_WORDS = (
    "will|won|shall|gonna|gunna|going|should|ought|about to|bound|itll|thatll|theyll|youll|therell|wholl|cannot|can['’]?t|can see|could|"
    "not|never|no|isn|aren|ain|reckon|think|guess|suspect|expect|imagine|doubt|estimate|estimating|figure|bet|wager|predict|"
    "fancy|fear|foresee|envisage|anticipat|sens|bracing|sure|certain|confident|convinced|positive|adamant|optimistic|pessimistic|"
    "resigned|worried|afraid|surprise|amazed|shocked|astonished|stunned|say|call|put|lay|swear|know|feeling|hunch|gut|suspicion|"
    "inkling|vibe|instinct|money|knee|bones|nose|mark it|read|theory|tip|take|don['’]?t|forecast|odds|chance|likely|unlikely|"
    "probably|definitely|surely|realistically|inevitabl|guaranteed|undoubtedly|likelihood|probability|sooner|at this|on current|"
    "on this|on that|on recent|the way|mark my|trust me|watch|wait|look|feel|seem|smell|sound|give|come|leaning|tempted|wonder|"
    "something tells|had to|ask me|easily|quid|tenner|fiver|to one|in two|in three|in four|in five|in ten"
)


def by_letter(words: list[str]) -> str:
    """`words` as one branch per first letter: a place in a sentence is tried against its own few, not all of them."""
    letters: dict[str, list[str]] = {}
    for word in words:
        letters.setdefault(word[0], []).append(word[1:])
    return "|".join(f"{first}(?:{'|'.join(rest)})" for first, rest in letters.items())


_CUE = _rx(rf"['’](?:ll|d)\b|\b(?:{by_letter(_CUE_WORDS.split('|'))})|\d(?: ?%| to \d| in \d|[/-]\d)")


def worth(text: str) -> bool:
    """One look over a note before it is split, and over a sentence before it is read: with no cue there is no guess."""
    return _CUE.search(text.lower()) is not None


# -- what makes it none ----------------------------------------------------------

#: Said of the whole sentence.
_NEVER = _rx(
    r'\?|"|^(?:\W*)(?:maybe|perhaps|i (?:might|may)|do|does|did|would|(?:could|can)(?!\'t| (?:\w+ )?see\b)|should(?! (?:be|take|clear)\b)|shall|are|'
    r'what|when|where|who|why|how|which|have|has|wonder(?:ing)?|thinking (?:i|we|about|of)|ask|check|let|let \'s|please|'
    r"hopefully|hoping|hope|fingers crossed|wish(?:ing)?|if only|imagine if|suppose|say no|dreaming|praying|aim(?:ing)?|goal|target|plan(?:s|"
    r"ning(?! permission))?|policy|rule|tip|note to self|to do|todo|"
    r"recipe|lyrics?|song|story|novel|chapter|ch|scene|draft|script|screenplay|poem|quote|headline|(?:note )?to self|horoscope|book idea|d&d|"
    r"(?:\w+ )?review(?=:)|in (?:chapter|(?:the|my|our) (?:comic|story|book|film|novel|play|game))|"
    r"apparently|instructions?|otherwise|or else|can't think|hypothesis|we expect (?:all|staff|you|every\w+|employees)|not (?:sure|certain) (?:if|wh\w+|"
    r"how)|reminder|remember|remind|allow|assume|never|don't (?!think|see|expect|reckon|fancy|believe|imagine)|always|make sure|tell|old diary)\b"
    r"|\b(?:whether|story idea|wants? to know|instructions|(?<!you )(?:ask|asks|asked|asking) (?:if|me|us)|the narrator|the character|the villain|"
    r"the baron|npc|i hope|we hope|here 's hoping|i wish|i 'd love|i 'd like|we 'd like|i want|we want|i wonder|i promise|promised|i swear i|"
    r"called it|expected to|scheduled to|always think|we 'll see|time will tell|will know|see you|"
    r"expecting (?:an? |the |my |our |some |\d+ )?(?:\w+ )?(?:parcel|package|post|delivery|call|visitors?|guests?|company|reply|letter|email|baby)\b(?! to )|years? (?:on \w+ )?since|suppose|called it|"
    r"so much for|turned out|paid up|as predicted|told you|bet slip|(?:was|were|wasn't|weren't) gonna|(?:i|we) (?:was|were|felt)|or (?:heads|it|we|you|"
    r"they|he|she|i) (?:'ll|will|won't)|all bets|you bet|once (?:in a|upon)|in (?:a perfect|an ideal) world|would love|would like|used to|"
    r"best before|chance of a lifetime|my estimate (?:'s|is )?(?:attached|enclosed)|if (?:i|we) (?:ever )?(?:won|win|had|were|could|got) (?!to ))\b"
)
#: A condition first: "If it rains Saturday ...".
_IF = _rx(r"^\W*(?:and |but |so )?(?:if(?! (?:i|you) (?:had to|have to|ask me|were to|was to))|unless|when(?:ever)?|in case|had (?:i|we)|suppose)\b")
#: Somebody else's word before the claim, or after it.
_THEIRS = _rx(
    r"(?<!')\b(?!(?:i|we|travel|expense|expenses|insurance|a|an|the|gets?|be|being|gut|quid|tenner|fiver|money|something|instinct|feeling|dollars|"
    r"pounds|bucks|euros|hunch|nose|bones|head|heart|one|five|ten|twenty|fifty|\d+)\b)[\w'.-]+(?: keeps?| \w+ly| all| also)? "
    r"(?:(?<!will )(?<!to )(?<!gonna )(?<!'ll )says?(?! (?:yes|no|sorry|it needs)\b)|said|thinks?|thought|reckons?|bets?|believes?|predicts?|"
    r"guess(?:es)?|expects?|suspects?|claims?|insists?|swears?|told|tells|wrote|writes|announced|forecasts?|warns?|warned|estimates?|"
    r"promises|figures|(?:is|'s|are|'re) (?:convinced|adamant|certain|sure|predicting|forecasting|expecting|betting|calling|expected|due|scheduled|"
    r"saying)|has \w+ (?:down|\w+ing))\b"
    r"|\bsaid (?:the|my|our|his|her)\b|\b(?:keeps?|kept) saying\b|\bweather app\b|\baccording to\b|\b(?:per|as per)\b|\bforecast(?:s|ers?| says| is|"
    r" for|:)|\b(?:analysts?|economists?|experts?|pundits?|bookies|bbc|reuters|met office|bureau|patch notes|leaflet|brochure|website|email from|"
    r"letter from|memo)\b"
    r"|\b(?!my\b)[a-z]+ 's (?:\w+ )?(?:guess|bet|prediction|estimate|view|theory|opinion)\b|\b(?:his|her|their|your) (?:guess|bet|prediction|estimate|"
    r"view|hunch|theory)\b"
)
#: A dare or a kindness, not a guess: "I bet you can't", "I bet you're tired".
_YOU = _rx(r"^(?: that)? you(?!(?: 'll| will| won't) (?:see|regret|hate|love|be)\b)\b")
#: "Guess who", "bet. See you there".
_ASIDE = _rx(r"^(?:\.|(?:[£$€] ?)?\d+ on\b|(?:who|what|where|how|when|which|why)\b)")
_OUGHT = _rx(r"\b(?:i|we|you|they|he|she|people|everyone|someone) (?:should(?! be\b)|must|need to|ought to|have to|'d better)\b"
    r"|\b(?:i|we|you) (?:really )?need\b")
#: What is arranged, not guessed at, when nobody shows any doubt of it.
_ARRANGED = _rx(
    r"\b(?:meeting|appointment|appt|dentist|flight|train|bus|kick[- ]?off|deadline|due|party|class|lesson|course|session|shop|office|concert|gig|doors|"
    r"bins?|class|training|service|roofer|plumber|sam|staff|servers|premium|works|"
    r"applications?|registration|sale|exam|lecture)\b.*\b(?:be (?:at|on|in|held|there|here|round|open|closed|\d)|start|open|close|begin|run|resume|"
    r"leave|depart|arrive|finish|drive)\b|\bwill (?:drive|bring|collect|pick up|have (?:his|her|their) \w+)\b"
)
_RESOLVE = _rx(r"\bif it (?:'s the last thing|kills)|\bno (?:matter what|excuses)\b|\bcome what may\b|\bfrom now on\b|\bpolicy\b|\bdecision made\b|"
    r"\bten working days\b|\bworking days\b")
#: A time that is some event's, whose day is not known.
_IMPLIED = _rx(
    r"\b(?:by|before|by the time|until|till|once|after|when|at|this|next|for|during|within|past|over|of) (?:the |my |our |her |his |their |its |this |"
    r"next |we |they |he |she |i )?(?!least|most|all\b|first\b|one\b|time\b|it\b|that\b|moment\b)[a-z]{3,}"
    r"|\b(?:results?|announcement|season|minimum|tops|earliest|soon|eventually|one day|someday|again|ever|never|in the end|another)\b"
)
#: What it is about, for one with no time: more than "she'll like it".
_BARE = _rx(r"^(?:it|he|she|they|that|this)(?: (?:'ll|will|won't|gonna|'s|'re|isn't|aren't))* [\w']+(?: (?:it|that|this|them|me|him|her|us))?$")


#: A stake, a number, a picture of it: these are only said of what is to come, so "Priya handing in her notice" will do.
_STRONG = _rx(
    r"\b(?:bet|wager|money|odds|chances?|tenner|fiver|quid|says?|gut|prediction|guess|expect\w*|brac\w+|see|imagine|surely|rate|predict|unlikely|likely|"
    r"wonder|surprised?|shocked|ask me|had to|"
    r"amazed|astonished|lucky|way|give|fancy|call\w*)\b|\d")
_DEADLINE = _rx(r"\b(?:by|before|until|till|come|within) (?:(?:the|my|our|her|his|their|we|i|he|she|they|it) )?[a-z']{2,}")
#: Over, but its result is not in: "I've failed that paper", "he's got another summer in him".
_PENDING = _rx(r"\b(?:i|we) 've (?:just )?(?:failed|passed|bombed|aced|flunked|blown|smashed|lost|messed|got (?:the|it|in))\b|'(?:s|"
    r"ve) got (?:another|one more|\w+ more)\b")
#: Said of how it feels, not of what will be.
_IDIOM = _rx(
    r"\b(?:kill me|be the death|drive me|eat (?:a horse|the whole)|hind legs|outlive (?:me|us)|of (?:your|my) life|sun burns|(?:head|brain|"
    r"heart) \w+ \w* ?(?:explode|burst)|go(?:ing)? (?:mad|insane|spare|mental)|die of|end of the world|"
    r"boys will be boys|time will tell|que sera|over my dead body|when hell freezes|pigs)\b"
    r"|\bnever (?:mind|know|ever)$"
)
_CLAUSE = _rx(r"[,;]| (?:because|but|and|now it|now that|with the|with my) ")
#: How a thing is now, or always is.
_NOW = _rx(r"\b(?:today|now|currently|best|worst|already|too \w+ to|in \w+ years)\b")
_GENERAL = _rx(r"\b(?:if|when|unless) you\b|\banything that\b|\byou 'll\b|\b(?:always|usually|often|do that)\b|(?<!seen it )\bevery (?:year|spring|"
    r"summer|time|day|week)\b|\beach\b")


_HEDGED = _rx(r"\b(?:probably|likely|surely|doubtless|no doubt|certainly|definitely|bound to|sure to|certain to|doomed|inevitably|eventually|"
    r"sooner or later|easily|one day|\d+ ?%)\b")
_PARTICULAR = _rx(
    r"^(?:[\w' :,]*: )?(?:(?:and|but|so|also|honestly|still|yeah|nah|ok|well|tbh),? )*(?:(?:i|the|my|our|her|his|their|this|that|these|those|he|she|they|we|"
    r"it)\b|(?!hands|shops|everyone|people|kids|men|women|nobody|roses)[\w'-]+(?: [\w']+){0,4}? (?:'s |is |are |isn't |aren't )?(?:'ll|will|won't|gonna|"
    r"\w+ing)\b)"
)
_RESOLVED = _rx(r"\b(?:i|we) (?:'ll |will )?(?:never|always)\b(?! gonna)|\blike that\b|\bforget\b|\bgo along\b")


#: The stances nobody uses of their own plans.
_FORESEEN = _rx(r"\b(?:expect\w*|bet|wager|know|predict|fear|foresee|shouldn't think|odds|chances?|feeling|hunch|gut|surprised?|amazed|doubt|"
    r"imagine|sense|suspect)\b|\d ?%")
_HIDDEN = _rx(r"^(?:it|he|she|they|that|this|the|my|our|baby|her|his)\b(?:(?! (?:older|better|worse|lovely|great|awful|good|nice|proud)\b).)*$")


def _sureness(stance: str) -> str:
    if _FORESEEN.search(stance):
        return "foreseen"
    return "strong" if _STRONG.search(stance) else ""


def _claims(said: str) -> tuple[str, str, str] | None:
    """`(what stands before the stance, the claim, how sure in a word)`, for a sentence that shows how sure the writer is."""
    lead = _LEAD.search(said)
    if lead is not None:
        return _led(said, lead.start())
    trail = _TRAILS.search(said)
    if trail and len(said[: trail.start()].split()) > 1:
        return "", said[: trail.start()].strip(" ,:;-"), ""
    return None


def _led(said: str, start: int) -> tuple[str, str, str] | None:
    """`_claims` for a stance that starts at `start`."""
    #: The longest of those that start there: "I'd be surprised if", not "I'd".
    end = max(m.end() for each in _EACH if (m := each.match(said, start)))
    before, after = said[:start], said[end:].strip(" ,:;-")
    after = _TRAILS.sub("", after).strip(" ,:;-") or after
    if start > 20 and _ahead(before):
        return "", before + after, ""
    if len(after.split()) > 1:
        #: "I'd say there's a slim chance it goes our way": the second is the stance that counts.
        inner = _claims(after)
        if inner is not None and not inner[0] and len(inner[1]) < len(after) and after.endswith(inner[1]):
            return before, inner[1], inner[2]
        return before, after, _sureness(said[start:end])
    before = before.strip(" ,:;-.")
    return ("", before, "") if len(before.split()) > 1 else None


def _decided(who: str, then: str, sure: bool, said: str) -> bool:
    """Whether the writer has the say in it: "I'll buy", not "we'll lose"."""
    if who not in _OWN and who not in ("", "'m", "'re"):
        return False
    verb = re.sub(rf"^{_ADV}", "", then.strip() + " ").strip()
    if re.search(r"n't|never|not", said) and verb.split(" ")[0] in _BEFALLS and not re.match(r"be \w+ing", verb):
        return False
    if not sure and verb.split(" ")[0] in ("finish", "find", "earn", "do", "get", "look", "run", "only", "have", "see", "take", "make", "stay", "pay", "spend"):
        return True
    return verb.split(" ")[0] not in _BEFALLS or bool(_DECIDES.match(verb))


def _subject(claim: str, m: re.Match[str]) -> str:
    """Who a match of `_FUTURE` is about: "i" of "i 'm gonna", the word before a "'re"."""
    who = m.group("who") or ""
    if who == "'m":
        return "i"
    if who in ("'re", "'s"):
        return next(iter(claim[: m.start("who")].split()[-1:]), "")
    return who


def _ahead(claim: str, sure: bool = True) -> bool | None:
    """Whether the claim is about what is to come. None: it is the writer's own to decide."""
    found = False
    #: No "'ll", "will", "shall", "won't", "gonna" or "to": nothing for `_FUTURE` to find, and it is the slow one.
    for m in _FUTURE.finditer(claim) if any(word in claim for word in ("ll", " to", "won't", "gonna")) else ():
        who = _subject(claim, m)
        if who == "you":
            continue
        if not _decided(who, m.group("then"), sure, m.group(0)):
            found = True
        elif not found:
            return None
    if found or _TURN.search(claim) or _SHOULD.search(claim):
        return True
    return next((said for m in _GOING.finditer(claim) if (said := _under_way(m, sure)) is not False), False)


def _under_way(m: re.Match[str], sure: bool) -> bool | None:
    """`_ahead` of one "is leaving": the writer's own is a plan, unless it is what befalls them."""
    verb = m.group("verb")
    negative = "n't" in m.group(0) or bool(re.search(r"never|not", m.group("not") or ""))
    if m.group("who") in _OWN:
        fated = _WON if negative else _LOST | {"getting"} if sure else _LOST
        if verb not in fated:
            return None
    return negative or sure and verb in _TURNING


def _by_stance(before: str, claim: str, how: str, timed: bool) -> bool:
    if _THEIRS.search(before) or _THEIRS.search(claim) or _YOU.match(" " + claim) or _ASIDE.match(claim) or _OUGHT.search(claim):
        return False
    ahead = _ahead(claim)
    #: "I expect we'll be paying more": what the writer foresees of themselves, where "I think I'll have soup" is a plan.
    if ahead is not False:
        return ahead or how == "foreseen"
    return bool(_PENDING.search(claim)) or _unknown(claim, how != "", timed)


#: "I'd say the blue one": a choice.
_ONE = _rx(r"^(?:the|a|this|that) (?:\w+ )?ones?[.!]*$|^that makes sense")
#: "Everyone enjoyed Saturday", and not "it gets cancelled", "we're screwed".
_REGULAR_PAST = _rx(r"^(?:[\w'-]+ ){1,3}(?<!be )(?<!is )(?<!are )(?<!'s )(?<!'re )(?<!'m )(?<!gets )(?<!get )(?<!getting )(?<!isn't )(?<!aren't )(?!need|speed|feed|bleed|succeed|exceed|proceed|breed|shed|seed)[a-z]{2,}ed\b")


def _unknown(claim: str, sure: bool, timed: bool) -> bool:
    """Whether a claim put in the present is of something nobody knows yet."""
    first = _CLAUSE.split(claim)[0]
    if _PAST.search(first) or _REGULAR_PAST.search(first) or _ONE.search(first) or not timed and _WANTING.search(first):
        return False
    timed = timed or bool(_DEADLINE.search(claim))
    if _COPULA.search(first):
        #: "90% sure it's dead", "my gut says it's a boy": so already, but nobody knows yet.
        return (timed or sure and bool(_HIDDEN.search(first))) and not _NOW.search(first)
    return sure or timed or claim.startswith("to be ") or bool(_IMPLIED.search(claim) or _VERBS_S.search(claim))


#: Said flat with its own day or hour, it is arranged: "the library will be closed on Monday", "it's out in March". A
#: forecast put as plainly has a day it comes by, or is of the weather.
_SCHEDULED = _rx(
    rf"\b(?:on|in|at|from|this|next|until|till) (?:the \d|{calendar_words.WEEKDAY_ALT_LOWER}|{calendar_words.MONTH_ALT_LOWER}|\d|noon|midnight)|"
    r"\b(?:today|tonight|tomorrow)\b"
)
_WEATHER = _rx(r"\b(?:rain|snow|pour|hail|freeze|flood|thaw|storm)(?:s|ing|y)?\b")
#: What is said against a doubt, not only told.
_MARKED = _rx(r"n't\b|\b(?:never|gonna)\b")
_BRIEF = _rx(r"\b(?:minutes?|mins?|hours?|hrs?)\b")


def _flat(said: str, timed: bool) -> bool:
    #: "It should be ready in 40 minutes" is over before anybody could be asked.
    if _BRIEF.search(said):
        return False
    if _THEIRS.search(said) or _ARRANGED.search(said) or _ahead(said, bool(_WITHIN.search(said))) is not True or _GENERAL.search(_CLAUSE.split(said)[0]):
        return False
    if re.match(r"^(?:\W|and |but |so )*(?:you|don't|turn|add|put|leave|feed|bake|set)\b", said):
        return False
    if _HEDGED.search(said) or _SHOULD.search(said):
        return True
    if _SCHEDULED.search(said) and not _WEATHER.search(said):
        return False
    if timed or _DEADLINE.search(said):
        return True
    #: With no time and no doubt shown, only what is said of somebody or something in particular: "shops will argue" is
    #: how shops are.
    #: "The warranty will cover parts" is how it is, too.
    return bool(_PARTICULAR.search(said) and _MARKED.search(said)) and not _RESOLVED.search(said)


def asked_on(sentence: str, written: datetime) -> date:
    """The day to ask about a sentence somebody says is a guess: the one it names, or a season on."""
    return promises_guess_when.just_gone(sentence, written) or promises_guess_when.when(sentence, written) or written.date() + UNDATED


def read(sentence: str, written: datetime) -> date | None:
    """The day to ask how `sentence` turned out, or None when it is no guess."""
    if not worth(sentence):
        return None
    said = _plain(sentence)
    if _NEVER.search(said) or _IF.search(said) or _RESOLVE.search(said) or _IDIOM.search(said):
        return None
    held = _claims(said)
    if held is None and not _ahead(said):
        return None
    day = promises_guess_when.when(sentence, written)
    if held is not None:
        guess, claim = _by_stance(*held, day is not None), held[1]
    else:
        guess, claim = _flat(said, day is not None), said
    if not guess:
        return None
    if day is not None:
        return day
    claim = claim.strip(" .!,")
    return None if _BARE.match(claim) and not _IMPLIED.search(claim) else written.date() + UNDATED
