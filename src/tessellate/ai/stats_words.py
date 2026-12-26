"""The words the Statistics page's ask box reads (`stats_read.py`), and nothing else: a question holding any other word
is not answered with a number, because a count that ignored a word is a count of something else."""

from __future__ import annotations


from tessellate.core.calendar_words import DAY_PARTS as _MINUTES, MONTH_ALT_LOWER
from tessellate.core.lazyre import lazy_compile

#: Slips the spelling pass cannot put right, for each is a word of its own or too far from the one meant.
SLIPS = (
    (lazy_compile(r"\b(this|last|per|every|each|which|a|the|by) moth\b"), r"\1 month"),
    (lazy_compile(r"\b(this|last|per|every|each|which) weak\b"), r"\1 week"),
    (lazy_compile(r"\bfotos?\b|\bpics?\b"), "pictures"),
    (lazy_compile(r"\bremindres?\b"), "reminders"),
    (lazy_compile(r"\bcategorys\b"), "categories"),
    (lazy_compile(r"\buntaged\b"), "untagged"),
    (lazy_compile(r"\boverdew\b"), "overdue"),
)
#: What a note can go without, and the ways to say that it does.
_BARE = r"(?:tags?|links?|categor(?:y|ies)|folders?)"
_LACKS = r"(?:(?:that |which )?(?:(?:are|is) )?(?:lack(?:s|ing)?|missing|(?:in )?need(?:s|ing)?(?: of)?)|(?:that |which )?(?:have|has|with) no|without)(?: (?:a|any|some|their))?"
#: Said short, read in full, so each phrase below has one form.
LONG = (
    (lazy_compile(r"[\u2018\u2019]"), "'"),
    (lazy_compile(r"\bhow'?s\b"), "how is"),
    (lazy_compile(r"\bwhat'?s\b"), "what is"),
    (lazy_compile(r"\bwho'?s\b"), "who is"),
    (lazy_compile(r"\bwhen'?s\b"), "when is"),
    (lazy_compile(r"\bi'?ve\b"), "i have"),
    (lazy_compile(r"\bi'm\b|\bim\b"), "i am"),
    (lazy_compile(r"\b(have|do|did|is|are|has|does)n'?t\b"), r"\1 not"),
    (lazy_compile(r"^about how (many|much)\b"), r"how \1"),
    #: "Any lacking tags?" is of the notes without one, whichever word says so and with the notes left unsaid.
    (lazy_compile(r"\b(?:needs?|needing|to be) (?:tagging|tagged)(?=[?.!]*$)"), "with no tags"),
    (lazy_compile(rf"\b(any|which|how many|do i have) missing ({_BARE})(?=[?.!]*$)"), r"\1 notes with no \2"),
    (lazy_compile(rf"\bnotes? {_LACKS} ({_BARE})\b"), r"notes with no \1"),
    (lazy_compile(rf"^((?:(?:do i have|have i got|are there|is there|show me|list) )?)(any|anything|which|what|how many)(?: ones?| things?| of them)? {_LACKS} ({_BARE})\b"), r"\1\2 notes with no \3"),
    (lazy_compile(r"\bnotes with no (?:categories|folders?)\b"), "notes with no category"),
    (lazy_compile(r"%"), " percent "),
    (lazy_compile(r"\bwhat did i (write|make|add|edit|change|draw) (?:last|most recently)\b(?! \w)"), r"when did i last \1"),
    #: "How many reminders do I have this week" is of the days they fall on.
    (lazy_compile(r"\bhow many reminders (?:(?:do i (?:still )?have|have i got|are there) (?:for |on |in )?(?=today|tomorrow|(?:this|next|the next)\b|\w+day\b)|(?=today|tomorrow|(?:this|next) (?:week|month)))"), "how many reminders are due "),
    #: "Notes that have a tag" is of no tag's name, so it is one phrase before a name is looked for after "tag".
    (lazy_compile(r"\btagged notes?\b|\bnotes? (?:do i have )?(?:(?:that|which) )?(?:have|has|with|are|is) (?:a |any |some )?(?:tags?|tagged)(?=[?.!]*$| (?:in|on|this|last|today|yesterday|since|from|during|before|after|over|by|per|at all|do i|did i|have i)\b)"), "notes wearing tags"),
    #: "Finished late this month" is not the end of this month.
    (lazy_compile(r"\b(finish(?:ed)?|done|completed?) late\b"), r"\1 tardy"),
    (lazy_compile(r"\bam i (?:more of )?an? (morning|night|evening|weekend|weekday)(?: person)? or (?:an? )?(morning|night|evening|weekend|weekday)(?: person)?\b"), r"do i write more in the \1 or in the \2"),
)

DAY_PARTS = {part: tuple(range(first // 60, last // 60 + 1)) for part, (first, last) in _MINUTES.items()}

#: The things, each by the ways it is named; the first that matches at a place wins, so the longer ones lead.
_NO = r"(?:(?:that |which )?(?:have|has|with|without|are|is|do not have|does not have)? ?(?:no|not|without|any)(?: any| a)? )"
_ARE = r"notes? (?:(?:that|which) )?(?:are|is) "
_HOLD = r"notes? (?:(?:that|which) )?(?:with|have|has|contain(?:s|ing)?|hold(?:s|ing)?|name|mention) (?:(?:a|an|any|some) )?"
THINGS = (
    ("notes_pictures", rf"{_HOLD}(?:pictures?|photos?|images?)"),
    ("notes_files", rf"{_HOLD}(?:files?|attachments?)"),
    ("notes_reminders", rf"{_HOLD}reminders?"),
    ("notes_tasks", rf"{_HOLD}(?:open )?(?:tasks?|to-?dos?|check ?boxes)"),
    ("loose", r"notes? with no links? (?:and|or) (?:no )?tags?"),
    ("to_check", r"notes? with a filing to check|filings? to check"),
    ("cards_due", r"(?:review ?|study ?|flash ?)?cards? waiting"),
    ("cards", r"(?:review ?|study ?|flash ?)?cards?"),
    ("unlinked", rf"notes? {_NO}(?:links?|linked)(?: to anything(?: else)?)?|(?:unlinked|orphan(?:ed)?|unconnected|isolated|loose) notes?|{_ARE}(?:unlinked|orphan(?:ed|s)?|unconnected|isolated)|orphans?|unlinked"),
    ("untagged", rf"notes? {_NO}(?:tags?|tagged)|{_ARE}untagged|untagged(?: notes?)?"),
    ("tagged", r"notes? wearing tags"),
    ("linked", rf"linked notes?|(?:{_ARE}|notes? (?:(?:that|which) )?(?:with|have|has) )(?:been )?(?:(?:a|any|some) )?(?:links?|linked)\b(?: to (?:another|others?)(?: notes?)?)?"),
    ("code", r"code files?|scripts?|source files?|programs?"),
    ("maps", r"(?:mind ?)?maps?"),
    ("steps", r"goal steps?|steps? (?:of|in|on|towards?) (?:my |a )?goals?"),
    ("recordings", r"recordings?|voice (?:notes?|memos?)"),
    ("minutes", r"minutes(?: of (?:recordings?|audio))?"),
    ("storage", r"(?:storage|disk)(?: space)?|space"),
    #: Pages that were read are a book's, and what the notes say about them answers.
    ("notes", r"notes?|entry|entries|pages?(?!(?: (?:did|have|had|do))? i(?:'ve)? read\b)"),
    ("words", r"words?"),
    ("links", r"links?|connections?"),
    ("tags", r"tags?"),
    ("categories", r"category|categories|folders?"),
    ("people", r"people|persons?"),
    ("places", r"places?|locations?"),
    ("reminders", r"reminders?"),
    ("tasks", r"tasks?|to-?dos?|check ?boxes|to-do items?"),
    ("goals", r"goals?"),
    ("promises", r"promises?|commitments?"),
    ("documents", r"documents?|docs?"),
    ("boards", r"(?:white)?boards?"),
    ("pictures", r"pictures?|photos?|images?"),
    ("files", r"files?|attachments?"),
    ("chats", r"chats?|conversations?"),
)
THING = lazy_compile(r"\b(?:" + "|".join(f"(?P<{key}>{said})" for key, said in THINGS) + r")\b")

#: "Notes with no pictures", which no list holds.
NOTES_WITHOUT = lazy_compile(rf"\bnotes? {_NO.replace('|any)', ')')}(?:pictures?|photos?|images?|files?|attachments?|reminders?|tasks?|to-?dos?|check ?boxes)\b")

#: What was done with a thing. A verb a thing has no entry for is a question about something else.
MAKE = r"write|writes|wrote|written|writing|make|makes|made|making|create[ds]?|creating|add|adds|added|adding|take|took|taken|taking|start(?:ed)?|begin|began|begun|save[ds]?|jot(?:ted)?|log(?:ged)?|have|has|had|got|own|keep|hold|holds|contain|set"
DONE = r"done|(?<=\bi )do|finish(?:ed|ing)?|complet(?:e|ed|ing)|tick(?:ed)?(?: off)?|check(?:ed)? off|close[ds]?"
LEFT = r"not (?:done|finished|completed|ticked(?: off)?)|un(?:finished|done|ticked)|open|left|outstanding|remaining|pending|still to do|to do|incomplete"
#: Per thing: (what is said, the list it means), the first that is said wins; "" is the plain making and having.
STATES: dict[str, tuple[tuple[str, str], ...]] = {
    "notes": ((r"edit(?:ed|ing)?|chang(?:e|ed|ing)|updat(?:e|ed|ing)|rewr(?:ite|ote|itten)|revis(?:e|ed|ing)|touch(?:ed)?|work(?:ed|ing)? on", "edited"),
        #: "Still open" is a task or a list, not a note that was opened, and "how much did I read" with no note named is what
        #: the notes say of reading ("|" is where the noun stood).
        (r"opened|opening|(?<=\bi )open|(?:(?<=\| did i )|(?<=\| have i ))read|look(?:ed)? at", "opened"),
        (r"consult(?:ed|ing)?|go back to|went back to", "used"),
    ),
    "words": (),
    "loose": (),
    "to_check": (),
    "cards": ((r"(?:come|coming|came|were|was|are) due|due", "cards"),),
    "cards_due": (),
    "links": ((r"draw|drew|drawn", "links"),),
    "tags": ((r"use[ds]?|using", "tags"),),
    "categories": ((r"use[ds]?|using", "categories"),),
    "people": ((r"mention(?:ed)?|name[ds]?|write about|wrote about|written about", "people"),),
    "places": ((r"mention(?:ed)?|name[ds]?|write about|wrote about|written about|go to", "places"),),
    "reminders": (
        (r"overdue|past due|miss(?:ed)?", "reminders_overdue"),
        (LEFT, "reminders_open"),
        (r"(?:done |finished |completed |finish |do )?(?:on|in) time", "reminders_on_time"),
        (r"(?:done |finished |completed |finish |do )?(?:late|tardy)", "reminders_late"),
        (DONE, "reminders_done"),
        (r"(?:fall(?:ing)?|fell|come|coming|came|were|was|are) due|due", "reminders_due"),
        (r"set(?: up)?", "reminders"),
    ),
    "tasks": ((LEFT, "tasks_open"), (DONE, "tasks_done")),
    "goals": ((LEFT, "goals_open"), (DONE + r"|reach(?:ed)?|achieve[d]?|hit|meet|met", "goals_done"), (r"set", "goals")),
    "steps": ((DONE + r"|take|took|taken", "steps_done"),),
    "promises": ((LEFT + r"|unkept|not kept", "promises_open"), (r"kept|keep|" + DONE, "promises_kept")),
    "documents": (),
    "code": (),
    "boards": ((r"draw|drew|drawn", "boards"),),
    "maps": ((r"draw|drew|drawn", "maps"),),
    "pictures": ((r"attach(?:ed)?|upload(?:ed)?|put in", "pictures"),),
    "files": ((r"attach(?:ed)?|upload(?:ed)?|put in", "files"),),
    "recordings": ((r"record(?:ed)?", "recordings"),),
    "minutes": ((r"record(?:ed)?", "minutes"),),
    "storage": ((r"use[ds]?|using|take up|takes up|taking up", "storage"),),
    "chats": (),
}
#: What a thing is when nothing says which: with no stretch of days a reminder "I have" is an open one.
PLAIN = {"tasks": "tasks_open", "steps": "steps_done"}
STANDING = {"reminders": "reminders_open"}

OLD_NOTES = lazy_compile(r"\b(?:to|in) (?:my |the )?(?:old|older|existing) notes?\b")
#: The notes only as where a thing is ("people my notes mention", "words in my Reading notes").
HOLDING = lazy_compile(r"\b(?:my|the|in|of|between|across)(?: \||(?! and\b| or\b) \S+)? notes?\b(?! (?:and|or|vs|versus) )")

UNITS = {
    "weekday": r"day of the week|days of the week|weekdays?", "hour": r"hours?|times?(?: of (?:the )?day)?", "day": r"days?", "week": r"weeks?",
    "month": r"months?", "year": r"years?", "category": r"category|categories|folders?", "tag": r"tags?|topics?|subjects?",
    "person": r"person|people", "place": r"places?",
}
UNIT = "|".join(f"(?P<{key}>{said})" for key, said in UNITS.items())
BY = lazy_compile(rf"\b(?:(?:broken|split|grouped) (?:down |up )?by|by|per|for each|each|for every|every|across)\s+(?:the |my )?(?:{UNIT})\b")
WHICH = lazy_compile(rf"\b(?:which|what)\s+(?:(?:is|are|was|were) )?(?:the |my |of my )?(?:{UNIT})\b")
A_UNIT = lazy_compile(r"\b(?:an?|per|each|every) (day|week|month|year)\b")

MOST = r"most|highest|top|biggest|largest|maximum|max|best|greatest|busiest|commonest"
LEAST = r"least|fewest|lowest|smallest|minimum|min|quietest|worst|rarest"
END = lazy_compile(rf"\b(?:(?P<least>least (?:used|common|active|busy|productive|written)|{LEAST})|(?P<most>most (?:used|common|active|busy|productive|often|frequent(?:ly)?|popular|mentioned|mentions|written)|{MOST}))\b")
#: Which words, where only how many is counted.
WHICH_WORDS = lazy_compile(r"\b(?:top|(?:most|least) (?:used|common|frequent|popular|written)|commonest|rarest|what|which) words?\b")
#: "How many times have I written tomato": whatever is left over is the word.
TIMES = lazy_compile(r"^how many times (?:have|did|do) i (?:write|written|wrote|typed?)\b")
#: "my busiest month", "the top tags": the end of a grouping named straight after it.
END_OF = lazy_compile(rf"\s*(?:\d+ )?(?:{UNIT})\b")

LONGEST = lazy_compile(r"\b(longest|shortest|biggest|most linked|best linked|most connected) (?=notes?\b|entry\b)")
LAST = lazy_compile(
    r"\b(?:(?P<since>how long (?:is it (?:since )?|has it been (?:since )?|ago (?:did )?|since )|(?:how many )?days (?:(?:has it been |is it )?since |ago (?:did )?))(?:i |my )?(?:have |did )?(?:last )?"
    r"|when did i last |when (?:was|is) the (?:last|latest|most recent) time (?:that )?i |(?:the )?last time (?:that )?i )(?!(?:is|are|was|were)\b)"
)
#: "when did I start": the first note, asked with no verb of writing in it.
START = lazy_compile(r"^when did i (?:first )?(?:start|begin)(?: (?:writing|using) (?:this|here|notes|it))?$")
FIRST = lazy_compile(r"\b(?:when did i first |when was the first time (?:that )?i |(?:the )?first time (?:that )?i )")
NEXT = lazy_compile(r"\b(?:when|what) (?:is|are) (?:my |the )?next reminders?(?: due)?\b")
STREAK = lazy_compile(r"\b(?:writing )?streaks?\b|\bdays? (?:in a row|running|straight|on end)\b|\bconsecutive days?\b")
AVERAGE = lazy_compile(r"\b(?:on average|average|avg|mean(?= (?:number|words?|length|notes?)\b)|typical(?:ly)?|how often|how frequently)\b")
PER_NOTE = lazy_compile(r"\bwords? a note\b|\b(?:words? )?(?:per|each|every|in (?:each|a|an average|every)) note\b|\bnote length\b|\blength of (?:my |a |the )?notes?\b|\bhow long (?:are|is|were) (?:my |a |the )?notes?\b|\bnotes? length\b")
SHARE = lazy_compile(r"\b(?:what |which )?(?:share|per ?cent(?:age)?|proportion|fraction|ratio)(?: of)?\b|\bhow much of\b")
SUMMARY = lazy_compile(
    r"^what happened\b|\b(?:summar(?:y|ise|ize)(?: of| for)?|overview(?: of)?|recap(?: of)?|sum up|round ?up)\b|"
    rf"^tell me about (?=my (?:notebook|notes|writing)$|(?:(?:this|last) )?(?:week|month|year|today|yesterday|{MONTH_ALT_LOWER}|20\d\d)(?: 20\d\d)?$)"
    r"|\bhow am i doing\b|\bhow (?:is|was|has) (?:my |the )?(?=day\b|week\b|month\b|year\b|it going\b)(?:it going)?|\bhow did (?=my (?:day|week|month|year) go\b)"
)
#: All of it, where a summary with no days is of this month.
WHOLE = lazy_compile(r"\bnotebook\b")
MY_UNIT = lazy_compile(r"\b(?:my |the |a )?(day|week|month|year)(?: go(?:ing|ne)?| been| look(?:ing)?)?\b")
#: Of the answer before it ("why?", "why was that so low"), or of days it names itself ("why did I write so little this week").
WHY = lazy_compile(r"^(?:but |and |so )?(?:(?:why|how come)(?: (?:is|was|were|are|that|it|this|so|the|many|few|much|little|low|high|number|count))*|what (?:is|was) (?:that|it|this) (?:from|made of|made up of))$")
WHY_OF = lazy_compile(r"^(?:but |and |so )?(?:why|how come)\b|\b(?:so|that|this|very) (?:many|few|much|little)\b")
USAGE = lazy_compile(r"\b(?:features?|tabs?|parts? of (?:the )?app|tools?)\b|^what (?:do|did|have) i (?:use|open)(?:d|ed)?(?: the)? most\b")
#: The features never opened, asked with no word for a feature ("what haven't I used").
UNUSED = lazy_compile(r"^(?:what|which)(?: ones?)? (?:have ?n[o']?t i|have i (?:never|not)|did i never|do i never|do ?n[o']?t i)(?: ever)? (?:used?|opened?|tried|try)(?: yet)?$")
#: What was done, not how many: the activity reader lists it.
DOINGS = lazy_compile(r"^what (?:did|have|had) (?:i|we) (?:do|done|been doing|get done|got done|work(?:ed)? on|write|written|make|made)\b(?!(?: about)?(?: the)? most)")
#: "notes with test": a plain word after "with" is one the notes say.
WITH = lazy_compile(r"\b(?:with|containing|including)\s+(?:the words?\s+)?(?!(?:no|an?|any|the|more|less|fewer)\b)([^|]+)$")
NEVER = lazy_compile(r"\b(?:never|not(?: i)?(?: ever)?|un)[ -]?(?:been )?(?:used|use|opened|open|tried|try)\b|\bunused\b|\bunopened\b")
COMPARE = lazy_compile(r"\b(?:compare[ds]?(?: (?:to|with|against))?|comparison|versus|vs|against|difference|more(?= (?:or less|or fewer)\b)|or less|or fewer|(?P<more>more|going up|speeding up)|(?P<fewer>less|fewer|going down|slowing(?: down)?))\b")
SIZE = lazy_compile(r"\bhow (?:big|large)\b|\bsize of\b|\bhow much (?:storage|space|disk(?: space)?)\b|\b(?:storage|space) (?:do|does|did|are|is)\b")
HOW_MANY = lazy_compile(r"\b(?:how many|number of|count(?: of)?|total(?: number(?: of)?)?|how much|amount of|tally(?: of)?)\b")
#: An amount, not a number of things: of money, distance or time unless it is of something the notebook holds. "How much
#: did I write" is of words.
AMOUNT = lazy_compile(r"\bhow (?:much|far|long|old|fast|heavy|tall|high|deep|late)\b|\bamount\b|\btotal\b|\bsum\b|\baltogether\b")
WRITING = lazy_compile(r"\b(?:writ(?:e|es|ing|ten)|wrote|jot(?:ted)?|typed?|not(?:e|ed|ing) down)\b")
#: "How many days until Christmas": the calendar's, not the notebook's.
UNTIL = lazy_compile(r"\bhow (?:many (?:more )?(?:days?|weeks?|months?|years?|hours?|sleeps)|long|much time)(?: (?:is it|are there|are left|left|to go|do i have))? ?(?:until|till|til|to|before)\b"
    r"|\bhow many (?:days?|weeks?|months?|years?) (?:ago|between|from|apart)\b(?!.*\b(?:writ|wrote|note))")
#: "How many words in "the quick brown fox"": of the words given, which Chat counts.
QUOTED = lazy_compile(r"(?i)\b(?:words|letters|characters) (?:are )?(?:there )?in [\"“][^\"”]+ [^\"”]+[\"”]")
#: "What is the best note about Lisbon": a judgement of what the notes say.
OPINION = lazy_compile(r"\b(?:best|worst|greatest|nicest) (?:notes?|entry|entries|ideas?)\b")
#: "How much has my rent changed": the amount a note gives, not notes edited. "How much has my writing changed" is a count.
CHANGED = lazy_compile(r"^how much (?:has|have|had|did) (?:my|our|the|his|her|their|its)\b(?!.*\b(?:writ|notes?\b|notebook|words?\b|entries|output|streak|tags?\b|links?\b)).* (?:chang|go(?:ne)? (?:up|down)|went (?:up|down)|increas|decreas|ris|rose|fall|fell|drop)")
#: "My smallest board": one board by what is on it, which Chat's list of boards knows, not the month with the fewest.
ONE_BOARD = lazy_compile(r"\b(?:biggest|largest|smallest|fullest|emptiest) (?:(?:white ?)?board|(?:mind ?)?map)\b(?! (?:month|week|day|year))")
#: "How often do I go to the gym": a habit the notes tell of, dated by what they say, not by how many there are.
HABIT = lazy_compile(r"^how (?:often|frequently) (?:do|did|have|am) i\b(?!.*\b(?:writ|wrote|jot|not(?:e|ing)\b|add|made?\b|mak|creat|tag|link|fil|finish|complet|tick|mention|us(?:e|ing)\b|open|captur|record))")
#: Asked of the world and not of the notebook, where nothing counted is named after it.
OF_THE_WORLD = lazy_compile(r"(?:when|where|why|who|whom|whose|is|are|was|were)\b(?! (?:there|i|we)\b)")
#: "Who did I mention", "who do I write about": people by their notes. "Who am I going with" is not.
WHO = lazy_compile(r"^(?:who|whom)\b(?=.*\b(?:mention|writ|wrote|most|least|appears?|comes? up))")
WHEN_MOST = lazy_compile(r"when (?:do|am) i\b")
YES_NO = lazy_compile(r"^(?:am|are|did|have|has|was|were|do|is|does) (?:i|we|my|there)\b")
LISTING = lazy_compile(r"^(?:what|which|show(?: me)?|list|find|open|give me|see)\b")
ANY = lazy_compile(r"\bany\b")

FOLLOW = lazy_compile(r"^(?:(?:and|but|now|then|ok|okay|so|also|plus|well)\s+)*(?:(?:what|how) about|what of|(?:the )?same (?:thing )?(?:for|in|with|but|on)|only|just|and|but|now|then|also|plus)\b")
BACK_REF = lazy_compile(r"\b(?:that|those|them|it|this)\b(?!\s+(?:day|week|month|year|morning|afternoon|evening|weekend)\b)")
STEP = lazy_compile(r"\b(?:the )?(?:(day|week|month|year|one|time) before(?: (?:that|it|last))?|previous (day|week|month|year|one)|before that)\b(?!\s+\w)")
NOW_AND_LAST = lazy_compile(r"\b(?:with|to|and|than|vs|versus|against)\s+(?:the )?(?:last|previous)(?: one)?$")

ALL_TIME = lazy_compile(r"\b(?:(?:of |for )?all time|ever|in total|altogether|overall|so far|in all|to date|all together|since (?:the (?:beginning|start)|i (?:started|began)))\b")
LATELY = lazy_compile(r"\b(?:lately|recently|these days|of late)\b")
BARE_MONTH = lazy_compile(rf"\b(?:{MONTH_ALT_LOWER})(?: \d{{4}})?\b")
BARE_YEAR = lazy_compile(r"\b(?:19|20)\d\d\b")
WEEKEND = lazy_compile(r"\b(?:(?:at|on|over|during) )?(?:the |my )?(weekends?|weekdays?)\b")
PART = lazy_compile(r"\b(?:(?:in|at|during|on) )?(?:the |my )?(morning|afternoon|evening|night)s?\b")
CLOCK = lazy_compile(r"\b(before|after) (\d{1,2})(?:(?::00)? ?(am|pm|o'?clock)\b|:00\b)|\b(before|after) (noon|midday|lunch)\b")
BETWEEN = lazy_compile(r"\bbetween (\d\d):00 and (\d\d):00\b")
#: Before a single day the date reader names on its own ("since last Monday").
SIDE = lazy_compile(r"\b(since|from|after|before|until|till|up to)\s+$")
#: "From yesterday" is that day; "from yesterday on" runs up to today.
ONWARD = lazy_compile(r"^\s+(?:on(?:wards?)?|(?:up )?(?:to|till|until) (?:now|today))\b")

#: A date straight after one of these is what the notes are about, not when ("notes about Christmas").
SUBJECT = r"about|mention(?:s|ed|ing)?|say(?:s|ing)?|contain(?:s|ing)?|regarding|with the words?|includ(?:e|es|ing)|tagged|(?<!no )(?<!any )(?<!a )tag|called|named"
#: "People did I mention in June": the doing, where "notes that mention June" is of a word.
MENTIONED = lazy_compile(r"\b(people|persons?|places?|locations?|who)((?: (?:did|do|have|has|are|were|was|get|got|i|my notes))*) mention(?:ed)?\b")
AFTER_SUBJECT = lazy_compile(rf"\b(?:{SUBJECT})\s+(?:the word\s+)?(?:the\s+)?$")
ABOUT = lazy_compile(rf"\b(?:that |which |who |i )?(?:write |wrote |written |writing |say |said |saying )?(?:(?<=notes )on(?! \|)|(?<=note )on(?! \|)|{SUBJECT.split('|tagged')[0]})\s+(?:the words?\s+)?(.*)$")
TAGGED = lazy_compile(r"(?:\b(?:that are |which are |are |is )?(?:tagged(?: as| with)?|with (?:the |a )?tag|(?:have|has|having|use|uses|using|under) the tag|the tag)\s+|#)")
IN_CATEGORY = lazy_compile(r"\b(?:in |under |from )?(?:the |my )?(?:category|folder)\s+(?=\S)")
#: Where a subject ends: the rest of the question goes on from one of these.
ENDS = frozenset(
    "did do does have has had was were is are in on at from this last these i my me each per by most least more less fewer than and or vs versus "
    "compared the a an | when how many much often total so far have not since between before after during ? that which who".split()
)
UNFILED = lazy_compile(r"\b(?:uncategori[sz]ed|unfiled|(?:with(?:out)?|have|has) (?:no |a |any )?category|not in (?:a|any) category|no category)\b")

#: Every other word a counting question is made of.
FRAME = frozenset(
    "a am an all any and are as at be been by can could did do does for from get gets give go going had has have how i in into is it its like many "
    "me much my mine myself no of on one ones only or our out over please plz per s show so some still take tell than thanks that the their them "
    "then there these they this those time times to today total u up us was we were what when where which who whole will with within would you your "
    "notebook tessellate app everything anything here now currently right already count counted counts number numbers amount exactly list see "
    "just also again really actually about did done if know want compare between both other another else different sort kind each every long ago "
    "average days day year month week using ever please".split()
) - frozenset("no will".split())
