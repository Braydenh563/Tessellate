"""Questions about a word itself, by rule: its plural, its past tense, a sentence that uses it, how it is said, and which of
two that sound alike is meant (L-chat-8402). The dictionary has the meanings; these are the forms it does not list."""

from __future__ import annotations

import re

from tessellate.ai import factgraph, composer_reference as reference, composer_reword
from tessellate.ai.composer_request import Request, choose

_PLURALS = dict(pair.split(":") for pair in (
    "child:children man:men woman:women person:people foot:feet tooth:teeth goose:geese mouse:mice louse:lice ox:oxen die:dice sheep:sheep deer:deer fish:fish moose:moose aircraft:aircraft series:series species:species salmon:salmon shrimp:shrimp "
    "cactus:cacti fungus:fungi nucleus:nuclei stimulus:stimuli syllabus:syllabuses octopus:octopuses crisis:crises analysis:analyses thesis:theses basis:bases axis:axes oasis:oases hypothesis:hypotheses diagnosis:diagnoses parenthesis:parentheses "
    "phenomenon:phenomena criterion:criteria bacterium:bacteria medium:media datum:data curriculum:curricula memorandum:memoranda index:indexes appendix:appendices matrix:matrices vertex:vertices formula:formulas antenna:antennas larva:larvae alga:algae "
    "leaf:leaves knife:knives life:lives wife:wives wolf:wolves shelf:shelves half:halves calf:calves loaf:loaves thief:thieves elf:elves self:selves scarf:scarves hoof:hooves potato:potatoes tomato:tomatoes hero:heroes echo:echoes veto:vetoes torpedo:torpedoes "
    "photo:photos piano:pianos radio:radios studio:studios video:videos quiz:quizzes passerby:passersby attorney:attorneys").split())
_ALSO = {"cactus": "cactuses", "octopus": "“octopi” is common too, but it comes from a mix-up with Latin", "syllabus": "syllabi", "index": "indices, mostly in maths", "formula": "formulae, in science", "antenna": "antennae, for insects", "fish": "fishes, for several kinds", "fungus": "funguses", "scarf": "scarfs", "hoof": "hoofs"}

_PLURAL = re.compile(r"\bplurals? (?:form )?(?:of|for)\s+(?:the word |an? )?(?P<w>[a-z-]+)$|(?:^|\b(?:word|name|term|say|call|called|spell|write|for|is|what'?s) )more than one (?P<w2>[a-z-]+)$")
_PAST = re.compile(r"\bpast (?:tense|participle|form|simple)\s+(?:of|for)\s+(?:the (?:word|verb) )?(?:to )?(?P<w>[a-z]+)$")
_SENTENCE = re.compile(r"\b(?:use|put) (?:the word )?(?P<w>[a-z-]+) in (?:a|one|an example) sentence$|\b(?:sentence|example sentence)s? (?:with|using|for|that uses?) (?:the word )?(?P<w2>[a-z-]+)(?: in it)?$")
_SAID = re.compile(r"\b(?:how (?:do|to|would|should) ?(?:you|i|u)? ?(?:pronounce|say the word)|pronunciation of|how is|pronounce)\s+(?:the word )?(?P<w>[a-zé-]+)(?: pronounced| said)?$")


def _plural_of(word: str) -> str:
    if word in _PLURALS:
        return _PLURALS[word]
    if re.search(r"(?:s|x|z|ch|sh)$", word):
        return word + "es"
    return word[:-1] + "ies" if re.search(r"[^aeiou]y$", word) else word + "s"


def _plural(word: str) -> str | None:
    if word in _PLURALS.values() and word not in _PLURALS:
        one = next(k for k, v in _PLURALS.items() if v == word)
        return f"**{word}** is already the plural. One is a **{one}**."
    if not reference.senses(word)[1]:
        return None
    made, also = _plural_of(word), _ALSO.get(word, "")
    tail = "." if not also else f" ({also})." if " " in also else f" (or {also})."
    return f"The plural of **{word}** is **{made}**{', the same as the singular' if made == word else ''}{tail}"


def pasts_of(word: str) -> list[list[str]]:
    """The past form of each irregular verb whose participle or past is `word`: "written" gives ["wrote", "write"]."""
    return [[row[1].split()[0], row[0]] for row in (*factgraph._IRREGULAR, *_MORE_PAST) if word in (*row[1].split(), *row[2].split())]  # noqa: SLF001


def participle(verb: str) -> tuple[str, bool] | None:
    """(the past participle, whether `verb` was past already) of a verb as it stands in a sentence; None for no verb."""
    for row in (*factgraph._IRREGULAR, *_MORE_PAST):  # noqa: SLF001
        if verb in row[1].split() or verb in (row[0], f"{row[0]}s"):
            return row[2].split()[0], verb in row[1].split()
    if verb.endswith("ed"):
        return verb, True
    base = next((b for b in (verb, verb.removesuffix("s"), verb.removesuffix("es"), f"{verb.removesuffix('ies')}y") if any(r[0] == "verb" for r in reference.senses(b)[1])), "")
    return (_regular(base), False) if base else None


def _past(word: str) -> str | None:
    found = next((row for row in (*factgraph._IRREGULAR, *_MORE_PAST) if row[0] == word), None)  # noqa: SLF001
    if found:
        past, done = " or ".join(f"**{p}**" for p in found[1].split()), found[2]
    elif reference.senses(word)[1]:
        done = _regular(word)
        past = f"**{done}**"
    else:
        return None
    subject = "They"
    return f"The past tense of **{word}** is {past}, and the past participle is **{done}**: “{subject} {found[1].split()[-1] if found else done}”, “{subject} have {done}”."


def _regular(word: str) -> str:
    if word.endswith("e"):
        return word + "d"
    if re.search(r"[^aeiou]y$", word):
        return word[:-1] + "ied"
    return word + word[-1] + "ed" if re.fullmatch(r"[^aeiou]*[aeiou][bdgmnprt]", word) else word + "ed"


_MORE_PAST = tuple(tuple(row.split(":")) for row in (
    "swim:swam:swum sing:sang:sung sink:sank:sunk shrink:shrank:shrunk spring:sprang:sprung steal:stole:stolen speak:spoke:spoken wake:woke:woken wear:wore:worn tear:tore:torn swear:swore:sworn bear:bore:borne freeze:froze:frozen weave:wove:woven "
    "write:wrote:written bite:bit:bitten hide:hid:hidden shake:shook:shaken take:took:taken throw:threw:thrown blow:blew:blown lie:lay:lain lay:laid:laid sleep:slept:slept sweep:swept:swept weep:wept:wept creep:crept:crept kneel:knelt:knelt "
    "mean:meant:meant deal:dealt:dealt think:thought:thought teach:taught:taught seek:sought:sought stand:stood:stood understand:understood:understood shoot:shot:shot hit:hit:hit hurt:hurt:hurt let:let:let shut:shut:shut cost:cost:cost cast:cast:cast "
    "burst:burst:burst split:split:split spread:spread:spread slide:slid:slid light:lit:lit win:won:won spin:spun:spun stick:stuck:stuck strike:struck:struck dig:dug:dug swing:swung:swung cling:clung:clung sting:stung:stung bind:bound:bound "
    "wind:wound:wound grind:ground:ground feed:fed:fed bleed:bled:bled breed:bred:bred spend:spent:spent bend:bent:bent sit:sat:sat tell:told:told show:showed:shown sew:sewed:sewn sow:sowed:sown forgive:forgave:forgiven become:became:become overcome:overcame:overcome").split())


def _in_a_sentence(request: Request, word: str) -> str | None:
    key, rows = reference.senses(word)
    if not rows:
        return None
    held = [str(row[2]) for row in rows if row[2] and re.search(rf"\b{re.escape(word[:max(4, len(word) - 2)])}", str(row[2]), re.I)][:2]
    if held:
        shown = "\n".join(f"- {s[:1].upper()}{s[1:].rstrip('.')}." for s in held)
        return f"{shown}\n\nHere **{key}** means {rows[0][1]}.\n\n{reference.WORD_CREDIT}"
    part = rows[0][0]
    shapes = {"n": ("Everyone in the room agreed that it came down to {w}.", "I had never thought much about {w} until that day."), "noun": ("I had never thought much about {w} until that day.",),
              "v": ("They wanted to {w} before the day was over.",), "verb": ("They wanted to {w} before the day was over.",), "r": ("She nodded {w} and went back to her book.",), "adverb": ("She nodded {w} and went back to her book.",)}
    line = choose(request, shapes.get(part, ("By the end of the week it all seemed rather {w}.",)), "sentence").replace("{w}", f"**{key}**")
    return f"{line}\n\n**{key}** means {rows[0][1]}.\n\n{reference.WORD_CREDIT}"


#: Said by a plain respelling, the stressed part in capitals. Only words people do ask about.
_SOUNDS = {k: v.replace("_", " ") for k, v in (pair.split(":") for pair in (
    "quinoa:KEEN-wah gif:gif_with_a_hard_g,_or_jif;_both_are_used acai:ah-sigh-EE gnocchi:NYOK-ee bruschetta:broo-SKET-ah croissant:krwah-SON,_or_kruh-SONT_in_English pho:fuh worcestershire:WUUS-ter-sher niche:neesh,_or_nitch_in_American_English epitome:ih-PIT-uh-mee hyperbole:hy-PUR-buh-lee "
    "colonel:KUR-nul queue:kyoo receipt:rih-SEET debris:DEB-ree,_or_duh-BREE facade:fuh-SAHD genre:ZHON-ruh meme:meem segue:SEG-way almond:AH-mund salmon:SAM-un subtle:SUT-ul debt:det island:EYE-lund aisle:eyel choir:KWY-er chaos:KAY-oss psychology:sy-KOL-uh-jee pneumonia:new-MOH-nee-uh "
    "mischievous:MIS-chiv-us espresso:ess-PRESS-oh schedule:SHED-yool_in_British_English,_SKEJ-ool_in_American draught:draft cache:kash awry:uh-RY anemone:uh-NEM-uh-nee rendezvous:RON-day-voo ballet:BAL-ay cliche:KLEE-shay entrepreneur:on-truh-pruh-NUR hors:or charcuterie:shar-KOO-tuh-ree "
    "chipotle:chih-POHT-lay jalapeno:hah-luh-PEN-yoh ratatouille:rat-uh-TOO-ee sriracha:sih-RAH-chah gyro:YEE-roh tzatziki:tsaht-SEE-kee macabre:muh-KAHB hierarchy:HY-er-ar-kee thyme:time sieve:siv yacht:yot wednesday:WENZ-day february:FEB-roo-er-ee nuclear:NEW-klee-er").split())}


def _pronounced(word: str) -> str | None:
    plain = word.replace("é", "e")
    if plain in _SOUNDS:
        return f"**{word}** is said **{_SOUNDS[plain]}**."
    if not reference.senses(word)[1]:
        return None
    return f"I have no sound guide for **{word}**: the built-in dictionary gives meanings, not pronunciation. Turn on [web search](#/settings/websearch) and I'll look it up.\n\n{_meaning(word)}"


def _meaning(word: str) -> str:
    from tessellate.ai import composer_teach

    return composer_teach.meaning(word) or ""


_ALIKE = {frozenset(k.split("/")): v for k, v in {
    "whos/whose": "**Who's** is short for “who is” or “who has”: who's coming? **Whose** asks who owns it: whose coat is this? “Whos” without the apostrophe is not a word.",
    "its/it's": "**It's** is short for “it is” or “it has”: it's late. **Its** means belonging to it: the dog wagged its tail. If “it is” fits, use the apostrophe.",
    "your/you're": "**You're** is short for “you are”: you're right. **Your** means belonging to you: your coat. If “you are” fits, use you're.",
    "there/their/they're": "**There** is a place or “there is”. **Their** means belonging to them. **They're** is short for “they are”: they're over there with their dog.",
    "to/too/two": "**Too** means also, or more than enough. **Two** is the number. **To** is for everything else: two of us went to the shop, and Sam came too.",
    "then/than": "**Than** compares: taller than me. **Then** is about time or what follows: first this, then that.",
    "lose/loose": "**Lose** is to no longer have, or not to win. **Loose** is the opposite of tight.",
    "who/whom": "**Who** does it, **whom** has it done to them: who called you? Whom did you call? If “him” would fit the answer, it is whom. In everyday writing, who is fine for both.",
    "less/fewer": "**Fewer** is for things you count: fewer cars. **Less** is for what you measure: less traffic.",
    "me/i": "Take the other person out and see what is left: “Sam and I went” (I went), “they asked Sam and me” (they asked me).",
    "practice/practise": "In British and Australian English, **practice** is the noun and **practise** the verb: practise daily, go to practice. American English uses **practice** for both.",
    "licence/license": "In British and Australian English, **licence** is the noun and **license** the verb. American English uses **license** for both.",
    "could of/could have": "It is **could have**. “Could of” is how “could've” sounds, but it is not correct in writing.",
    "alot/a lot": "**A lot**, two words. “Alot” is not a word.", "advice/advise": "**Advice** is what you give (a noun). To **advise** is to give it (a verb).",
    "everyday/every day": "**Every day** says when: I walk every day. **Everyday** describes a noun and means ordinary: everyday clothes.",
}.items()}
_WHICH = re.compile(r"^(?:is it|do (?:i|you) (?:use|say|write|spell it)|should (?:i|it be)|should i (?:use|say|write)|which is (?:right|correct)|when (?:do|should) i use|whats? the difference between|difference between)\W*(?P<a>[a-z' ]+?)\W+(?:or|and|vs)\W+(?P<b>[a-z' ]+?)\W*$")


def _which(low: str) -> str | None:
    found = _WHICH.match(low)
    if not found:
        return None
    said = {re.sub(r"^(?:to )?(?:use|say|write) ", "", w.strip()) for w in (found["a"], found["b"])}
    bare = {w.replace("'", "") for w in said}
    if len(said) < 2:
        return None
    return next((line for words, line in _ALIKE.items() if bare <= {w.replace("'", "") for w in words} and (said <= words or len(words) < 3 or "'" in "".join(words))), None)


def answer(request: Request) -> str | None:
    low = request.low.strip(" ?.!").replace('"', "").replace("“", "").replace("”", "")
    if request.given:  # how do you pronounce “quinoa”: the quoted word is the word
        low = f"{low} {request.given.lower()}"
    for pattern, reader in ((_PLURAL, _plural), (_PAST, _past), (_SAID, _pronounced)):
        if found := pattern.search(low):
            return reader(next(g for g in found.groups() if g))
    if found := _SENTENCE.search(re.sub(r"[\"“”?.!]", "", request.raw.lower()).strip()):  # `low` has lost its "in a sentence", which elsewhere means short
        return _in_a_sentence(request, found["w"] or found["w2"])
    return _which(low)


# --- the other voice ---------------------------------------------------------------------------

#: "The dog chased the cat": who, what they did, to whom.
_DID = re.compile(r"^(?P<a>(?:(?:the|a|an|my|our|his|her|their|your|some) )?(?:\w+ )?\w+) (?P<v>\w+) (?P<b>(?:the|a|an|my|our|his|her|their|your|some|\d+|me|him|them|us|it)\b(?: [\w'-]+){0,3}?)(?P<end>(?: (?:in|on|at|yesterday|today|last|after|before|with|for)\b.*)?)$", re.I)
_BY = {"i": "me", "he": "him", "she": "her", "we": "us", "they": "them", "you": "you", "it": "it"}
_DONE_TO = re.compile(r"^(?P<b>[\w' -]+?) (?:was|were|is|are) (?P<v>\w+) by (?P<a>[\w' -]+?)$", re.I)


def _passive(request: Request) -> str:
    """The same event told from the other side. Only a plain sentence turns by rule; the rest gets how it is done."""
    said = request.given.strip().rstrip(".!")
    found = _DID.match(said)
    forms = participle(found["v"].lower()) if found else None
    if not found or not forms:
        return "I can turn a short sentence like “The dog chased the cat” by rule, and that one is not shaped like it. To do it yourself: start with what the action is done to, add “was” or “is”, then the past participle, then “by” and who did it."
    done, past = forms
    to = {v: k for k, v in _BY.items() if k != "you"}.get(found["b"].lower(), found["b"])
    many = to.lower() in ("we", "they") or re.match(r"(?:some|\d+)\b", to) or (to.split()[-1].endswith("s") and not to.split()[-1].endswith("ss") and " " in to)
    be = ("were" if many else "was") if past else "am" if to == "i" else "are" if many else "is"
    return composer_reword._cap(f"{to} {be} {done} by {_BY.get(found['a'].lower(), composer_reword._mid(found['a']))}{found['end']}.")  # noqa: SLF001


def _active(request: Request) -> str:
    found = _DONE_TO.match(request.given.strip().rstrip(".!"))
    if not found:
        return "I can turn a short sentence like “The cat was chased by the dog” by rule, and that one is not shaped like it. To do it yourself: find who is doing it, put them first, and drop “was” and “by”."
    past = next((row[0] for row in pasts_of(found["v"].lower())), found["v"])
    return composer_reword._cap(f"{composer_reword._mid(found['a'])} {past} {composer_reword._mid(found['b'])}.")  # noqa: SLF001


def voiced(request: Request) -> str | None:
    """"rewrite in passive voice: ...", and back; None when no voice is named."""
    named = re.search(r"\b(?P<to>passive|active)(?: voice)?\b", request.low.replace(request.given.lower(), "")) if request.given else None
    return None if not named else _passive(request) if named["to"] == "passive" else _active(request)
