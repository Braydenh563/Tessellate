"""Explains and defines with no model: a written lesson, a country's facts, a word's meaning, or the encyclopedia (L-chat-8402).

Nothing here comes from the notes, and nothing is made up: each answer is a card written for the app, a dictionary sense
or an encyclopedia's own sentences, and the last two carry their source. When the reference has the subject but not what
was asked of it ("when", "who", "why"), the answer says so before it gives what there is.
"""

from __future__ import annotations

import functools
import json
import re
from dataclasses import replace
from pathlib import Path

from tessellate.ai import composer_known
from tessellate.ai import composer_reference as reference
from tessellate.ai.composer_reference import sentences
from tessellate.ai.composer_request import Request
from tessellate.ai.realise import join_items


def _shaped(request: Request, text: str) -> str:
    """The opening as it was asked for: one sentence, a list, or as it is."""
    parts = sentences(text)
    if request.brief:
        return parts[0] if parts else text
    if request.form in ("bullet points", "bullets", "list"):
        return "\n".join(f"- {p}" for p in parts)
    return text


# --- words ---------------------------------------------------------------------

_MEANING = re.compile(r"^(?:whats? |what's |what is |what are )?(?:the )?(?:(?:definition|meaning) of |define |what does |what do )(?:the (?:word|term|phrase) )?(?P<w>.+?)(?: means?| mean in english)?$")
_SAME_WORDS = re.compile(r"(?:synonyms?|another word|other words?|different word|similar words?|words? like|alternatives?) (?:for|of|to)?\s*(?:the word )?(?P<w>[a-z' -]+)$")
_OPPOSITE = re.compile(r"(?:opposite|antonyms?) (?:of|for|to)\s*(?:the word )?(?P<w>[a-z' -]+)$")
_SPELL = re.compile(r"(?:how (?:do|to|would) ?(?:you|i|u)? ?spell|^spell|spelling of|correct spelling (?:of|for))\s+(?:the word )?(?P<w>[a-z' -]+)$")
_STANDS = re.compile(r"(?:what (?:does|do|is) )?(?P<w>[a-z][a-z.&]{1,9}) (?:stands? for|short for|an? (?:acronym|abbreviation) for)$|(?:full form|long form) of (?P<w2>[a-z.&]{2,9})$")
_PARTS = {"noun": "noun", "n": "noun", "v": "verb", "a": "adjective", "s": "adjective", "r": "adverb"}


def _word(request: Request) -> str | None:
    low = re.sub(r"(?<=\w) (?:properly|correctly|right|for me)$", "", request.low.strip("\"'“” ").replace('"', ""))
    if (made := _stronger(low)) is not None:
        return made
    for pattern, reader in ((_SPELL, _spelt), (_SAME_WORDS, _same), (_OPPOSITE, _opposite), (_STANDS, _stands)):
        if found := pattern.search(low):
            return reader(next(g for g in found.groups() if g).strip())
    found = _MEANING.match(low)
    word = found["w"].strip() if found else request.object.lower().strip("\"'“” ?.!")
    return studied(word) or meaning(word) or reference.foreign(word)


#: "very tired" in one word, for the everyday ones.
_VERY = dict(pair.split(":") for pair in (
    "tired:exhausted, shattered, drained|hungry:starving, ravenous, famished|big:huge, enormous, vast|small:tiny, minute, minuscule|good:excellent, superb, outstanding|bad:awful, dreadful, terrible|happy:delighted, overjoyed, thrilled|"
    "sad:heartbroken, miserable, devastated|angry:furious, livid, enraged|cold:freezing, icy, frigid|hot:boiling, scorching, sweltering|scared:terrified, petrified|funny:hilarious, hysterical|pretty:beautiful, gorgeous, stunning|"
    "beautiful:stunning, exquisite, breathtaking|ugly:hideous, grotesque|clean:spotless, immaculate, pristine|dirty:filthy, grimy, squalid|old:ancient, elderly, antique|wet:soaked, drenched, sodden|dry:parched, arid|tasty:delicious, scrumptious|"
    "clever:brilliant, ingenious|smart:brilliant, gifted|stupid:idiotic, absurd|busy:swamped, snowed under|important:crucial, vital, essential|interesting:fascinating, gripping, compelling|boring:tedious, mind-numbing, dull|"
    "difficult:gruelling, arduous|hard:gruelling, arduous|easy:effortless, simple|fast:rapid, swift, lightning-quick|quick:rapid, swift|slow:sluggish, glacial|loud:deafening, thunderous|quiet:silent, hushed|bright:dazzling, brilliant|dark:pitch-black, gloomy|"
    "nice:lovely, delightful, charming|kind:generous, big-hearted|rich:wealthy, loaded, affluent|poor:destitute, penniless|strong:powerful, mighty|weak:feeble, frail|thin:skinny, slender, gaunt|fat:obese, stout|tall:towering, lofty|"
    "surprised:astonished, stunned, amazed|excited:thrilled, ecstatic|worried:anxious, distressed|nervous:petrified, on edge|sure:certain, positive|careful:meticulous, cautious|expensive:exorbitant, costly|cheap:a bargain, dirt cheap|"
    "crowded:packed, bustling|rude:insolent, offensive|shy:timid, withdrawn|sick:gravely ill|painful:excruciating, agonising|serious:grave, solemn|creative:inventive, imaginative|lazy:idle, slothful|sharp:razor-sharp, keen").split("|"))


def _stronger(low: str) -> str | None:
    """"a better word for very tired": one strong word in place of two."""
    found = re.search(r"\b(?:word|synonym|term)\w*\b.*? (?:for|instead of|than) [\"“']?(?:very|really|so|extremely) (?P<w>[a-z]+)[\"”']?$|^(?:very|really) (?P<v>[a-z]+) in (?:one|a) word$", low)
    word = (found["w"] or found["v"]) if found else ""
    return f"**{_VERY[word].split(', ')[0].capitalize()}**. Also good: {_listed(_VERY[word].split(', ')[1:])}." if ", " in _VERY.get(word, "") else f"**{_VERY[word].capitalize()}**." if word in _VERY else None


#: Everyday pairs the dictionary gives no opposite for, each true both ways.
_PAIRS = dict(p for pair in (
    "ancient:modern|enemy:friend|expand:shrink|arrive:depart|brave:cowardly|generous:stingy|polite:rude|victory:defeat|courage:fear|create:destroy|accept:refuse|attack:defend|include:exclude|gather:scatter|praise:criticise|"
    "noisy:quiet|rough:smooth|sharp:blunt|shallow:deep|stale:fresh|tight:loose|wealthy:poor|wise:foolish|cheerful:gloomy|humble:proud|lazy:hard-working|optimist:pessimist|optimistic:pessimistic|temporary:permanent|"
    "transparent:opaque|vertical:horizontal|villain:hero|war:peace|winner:loser|chaos:order|genuine:fake|guilty:innocent|hopeful:hopeless|increase:decrease|major:minor|maximum:minimum|rural:urban|simple:complicated|"
    "strict:lenient|sweet:bitter|tame:wild|tiny:huge|whisper:shout|sunrise:sunset|boring:exciting|calm:agitated|clumsy:graceful|confident:unsure|exhausted:energetic|freeze:melt|knowledge:ignorance|fancy:plain|hostile:friendly|introvert:extrovert|"
    "exciting:dull|love:hate|laugh:cry|beautiful:ugly|happy:sad|big:small|hot:cold|give:take|push:pull|summer:winter|day:night|future:past|success:failure|gain:lose|entrance:exit|student:teacher|predator:prey|supply:demand|private:public").split("|")
              for p in (pair.split(":"), pair.split(":")[::-1]))


def meaning(word: str) -> str | None:
    if len(word.split()) > 4:
        return None
    key, rows = reference.senses(word)
    if not rows:
        return None
    lines = [_sense(row) for row in rows[:3]]
    numbered = "\n".join(f"{i}. {line}" for i, line in enumerate(lines, 1))
    said = f"**{key}** {lines[0]}" if len(lines) == 1 else f"**{key}**\n\n{numbered}"
    #: "sonder" is no slip for "sounder" to one who means it, so the word that was read is named when it is not the one typed.
    typed = word.strip(" ?.!,\"'").lower()
    mended = f"I don't have “{typed}”. The nearest word is this one:" if reference.near(typed, articles=False) == key and not reference.is_word(typed) else ""
    return "\n\n".join(p for p in (mended, said, _near(key, rows[:2]), reference.WORD_CREDIT) if p)


GLOSSARY = "*From the study glossary built into the app, not your notes.*"


@functools.lru_cache(maxsize=1)
def _glossary() -> list[dict]:
    return json.loads((Path(__file__).parent / "data" / "study_terms.json").read_text(encoding="utf-8"))


def studied(word: str) -> str | None:
    """A term of study in plain words, from the glossary the app keeps; its own words are clearer than a dictionary's senses."""
    word = re.sub(r"^(?:a|an|the) ", "", word)
    row = next((r for r in _glossary() if word in (r["term"].lower(), *(a.lower() for a in r.get("aliases", [])))), None)
    return f"**{row['term']}**: {row['meaning']}\n\n{GLOSSARY}" if row else None


def _near(key: str, rows: list) -> str:
    """The words of the same and of the opposite meaning, in one line."""
    same = list(dict.fromkeys(w for row in rows for w in row[3] if w.lower() != key))[:5]
    away = next((row[4] for row in rows if row[4]), "")
    more = [f"Similar words: {', '.join(same)}." if same else "", f"Opposite: {_listed(away)}." if away else ""]
    return " ".join(m for m in more if m)


def _listed(words: str | list) -> str:
    return words if isinstance(words, str) else ", ".join(words[:3])


def _sense(row: list) -> str:
    part, what, example = _PARTS.get(row[0], row[0]), row[1], row[2] if len(row[2]) < 90 else ""  # the shelf cuts at 90: half an example is none
    if len(what) >= 170:
        what = re.split(r"[;,] (?=[^;,]*$)", what)[0]
    return f"({part}): {what[:1].lower()}{what[1:]}".rstrip(".") + "." + (f" For example: “{example}”." if example else "")


#: The words people ask this of most, by feel and in everyday use; the dictionary groups only exact equals ("happy": "glad").
SAME = dict(row.split(":") for row in (
    "happy:glad cheerful joyful content delighted pleased merry thrilled|sad:unhappy down miserable sorrowful gloomy upset heartbroken blue|good:great fine excellent decent solid pleasant strong|bad:poor awful terrible dreadful nasty rotten weak|big:large huge great vast enormous massive sizeable|"
    "small:little tiny slight compact minor miniature|nice:pleasant lovely kind agreeable friendly delightful|important:key major vital crucial significant essential main|beautiful:lovely gorgeous stunning pretty attractive striking elegant|interesting:absorbing gripping intriguing engaging curious fascinating|"
    "angry:cross furious annoyed irate mad livid outraged|tired:weary exhausted sleepy worn drained spent|hard:tough difficult tricky demanding challenging firm|easy:simple straightforward effortless painless light|fast:quick rapid swift speedy brisk|slow:gradual sluggish unhurried leisurely steady|"
    "smart:clever bright intelligent sharp quick brainy|funny:amusing witty hilarious comical humorous|scared:afraid frightened nervous fearful alarmed terrified|very:extremely highly really deeply truly|said:stated replied remarked told explained added mentioned|walk:stroll wander march stride amble hike|"
    "look:glance gaze stare peer watch glimpse|show:display present reveal demonstrate exhibit|help:assist support aid back guide|think:believe reckon consider suppose reflect feel|make:create build produce craft form construct|start:begin launch open commence|end:finish close stop conclude|also:too additionally besides moreover plus|"
    "because:since as for|however:but though yet still nevertheless|strong:powerful sturdy tough robust solid firm|brave:bold courageous fearless daring heroic|kind:caring gentle thoughtful considerate warm generous|new:fresh recent modern latest novel|old:aged ancient elderly vintage worn|cold:chilly cool freezing icy frosty|"
    "hot:warm boiling scorching roasting blazing|quiet:silent hushed calm still peaceful|loud:noisy deafening booming blaring|rich:wealthy affluent prosperous flush|amazing:astonishing incredible remarkable wonderful stunning|different:unlike distinct varied unusual separate|use:apply employ handle operate").split("|"))


def _thesaurus(word: str) -> list[str]:
    from tessellate import data

    return data.table("thesaurus.json")["words"].get(word, [])


def _same(word: str) -> str | None:
    key, rows = reference.senses(word)
    groups = [(row, [w for w in row[3] if w.lower() != key]) for row in rows]
    lines = [f"- **{', '.join(same[:6])}** ({_PARTS.get(row[0], row[0])}: {row[1]})" for row, same in groups if same][:3]
    everyday = [w for w in dict.fromkeys([*SAME.get(key or word, "").split(), *_thesaurus(key or word)]) if w != key][:8]
    if everyday:
        return f"Other words for **{key or word}**: **{', '.join(everyday)}**." + ("\n\nBy meaning:\n\n" + "\n".join(lines) if lines else "") + f"\n\n{reference.WORD_CREDIT}"
    if not lines:
        return meaning(word)
    return f"Other words for **{key}**:\n\n" + "\n".join(lines) + f"\n\n{reference.WORD_CREDIT}"


def _opposite(word: str) -> str | None:
    if pair := _PAIRS.get(word):
        return f"The opposite of **{word}** is **{pair}**."
    key, rows = reference.senses(word)
    found = next((row for row in rows if row[4]), None)
    if not found:
        return f"The built-in dictionary lists no opposite for **{key}**.\n\n{meaning(word)}" if key else None
    return f"The opposite of **{key}** is **{_listed(found[4])}**. Here {key} means {found[1]}.\n\n{reference.WORD_CREDIT}"


def _spelt(word: str) -> str | None:
    key, rows = reference.senses(word)
    if not rows:
        return None
    doubles = [f"a double {c}" for c in dict.fromkeys(a for a, b in zip(key, key[1:]) if a == b)]
    return f"**{key}**" + (f", with {' and '.join(doubles)}" if doubles else "") + f". It means: {rows[0][1]}."


def _stands(short: str) -> str | None:
    found = reference.article(short, mend=False)
    letters = re.sub(r"[^a-z]", "", short)
    if not found or found.title.lower() == short:
        return None
    first = "".join(w[0] for w in re.split(r"[\s-]+", found.title.lower()) if w and (w not in ("of", "the", "and", "for") or len(letters) > 3))
    whole = first == letters or "".join(w[0] for w in found.title.lower().split() if w not in ("of", "the", "and", "for")) == letters
    return f"{short.upper()} stands for **{found.title.lower() if found.title[1:].islower() else found.title}**.\n\n{found.text}\n\n{found.credit}" if whole or letters[:1] == found.title[:1].lower() else None


# --- countries -----------------------------------------------------------------

_NATION = re.compile(r"\b(?P<what>capital|population|currency|money|languages?|continent)\b(?: city)?(?: (?:of|in|is|do|does|used|spoken|they|speak|use|people|has|have))*\s+(?:the )?(?P<where>[a-zà-ÿ' -]{3,40}?)(?: (?:use|speak|have|on|in))?$")
_NATION_AFTER = re.compile(r"\b(?:what|which) (?P<what>language|currency|money|continent) (?:do|does|is|are|did)? ?(?:they |people )?(?:speak in |spoken in |use in |used in )?(?:the )?(?P<where>[a-zà-ÿ' -]{3,40}?)(?: (?:use|speak|have|on|in))*$")
_HOW_MANY = re.compile(r"\bhow many people (?:live|are|are there)(?: living)? in (?:the )?(?P<where>[a-zà-ÿ' -]{3,40})$")
_CAPITAL_OF = re.compile(r"^(?:(?:what|which) country (?:is|has) )?(?P<city>[a-zà-ÿ' -]{3,30}?) (?:is )?(?:the )?capital of (?:what|which)(?: country)?$")


def _nation(request: Request) -> str | None:
    low = request.low
    if found := _HOW_MANY.search(low):
        return _nation_fact("population", found["where"])
    for pattern in (_NATION_AFTER, _NATION):
        if (found := pattern.search(low)) and (said := _nation_fact(found["what"], found["where"])):
            return said
    if (found := _CAPITAL_OF.search(low)) and (name := next((n for n, r in reference.countries().items() if found["city"].strip() in [c.lower() for c in r["capital"]]), "")):
        return f"{found['city'].strip().title()} is the capital of **{name}**.\n\n{reference.COUNTRY_CREDIT}"
    return None


def _nation_fact(what: str, where: str) -> str | None:
    found = reference.country(where.strip())
    if not found:
        return None
    name, row = found
    of = f"the {name}" if name.startswith(("United", "Republic", "Democratic", "Netherlands", "Philippines", "Bahamas", "Maldives", "Czech", "Central African", "Federated", "Dominican Republic", "Gambia", "Solomon", "Marshall")) else name
    what = {"money": "currency", "languages": "language"}.get(what, what)
    if what == "population":
        said = _population(row.get("population") or 0)
        return f"About **{said}** people live in {of}. That is the figure when the app shipped, so today's will differ a little.\n\n{reference.PEOPLE_CREDIT}" if said else None
    values = row.get(what) or []
    if not values:
        return None
    many = len(values) > 1
    shown = f"**{join_items(values[:6])}**" + (f", and {len(values) - 6} more" if len(values) > 6 else "")
    lead = {"capital": f"The capital{'s' * many} of {of} {'are' if many else 'is'} {shown}.", "currency": f"{of[0].upper()}{of[1:]} uses the {shown}.",
            "language": f"The official language{'s' * many} of {of} {'are' if many else 'is'} {shown}.", "continent": f"{of[0].upper()}{of[1:]} is in {shown}."}[what]
    return f"{lead}\n\n{reference.COUNTRY_CREDIT}"


def _population(n: int) -> str:
    if n >= 10**9:
        return f"{n / 10**9:.2f}".rstrip("0").rstrip(".") + " billion"
    return (f"{n / 10**6:.1f}".rstrip("0").rstrip(".") + " million") if n >= 10**6 else f"{round(n, -3):,}" if n else ""


# --- the encyclopedia --------------------------------------------------------------

_ASKED = re.compile(r"^(?P<q>who|when|where|why|how (?:many|much|far|big|long|old|tall|high|deep|fast|heavy)|how|which|what)\b(?:'s| is| are| was| were| did| does| do| has| have)?\s*(?P<rest>.*)$")
_DEED = re.compile(r"^(?P<verb>wrote|write|painted|invented|discovered|founded|created|built|composed|directed|started|made|won|designed|sang|developed|leads?|runs?|owns?)\s+(?P<of>.+)$")
_LAST_VERB = re.compile(r"\s+(?P<verb>end(?:ed)?|start(?:ed)?|begin|began|happen(?:ed)?|die[ds]?|born|sink|sank|fall|fell|built|invented|discovered|founded|made|released|erupt(?:ed)?|open(?:ed)?|published|written|killed|located|found)$")
_ENDINGS = {"end": r"\bend(?:ed|s)?\b|\bto\b.{0,20}\d{4}|[–-]\s?\d{4}", "start": r"\bstart(?:ed)?|\bbeg[au]n|\bfrom\b", "begin": r"\bstart(?:ed)?|\bbeg[au]n|\bfrom\b", "die": r"\bdied?\b|[–-]\s?(?:\w+ )*\d{4}", "born": r"\bborn\b|\(",
            "write": r"\bwr(?:itten|ote)|\bby\b|\bauthor", "wrote": r"\bwr(?:itten|ote)|\bby\b|\bauthor", "painted": r"\bpaint|\bby\b", "made": r"\bmade|\bcreated|\bby\b", "won": r"\bwon\b|\bwinner"}
_YEAR = re.compile(r"\b(?:1\d{3}|20\d{2})\b|\bcentur|\b(?:BC|BCE|AD)\b|\bmillion years\b")


def _asked_parts(request: Request) -> tuple[str, str, str]:
    """(the question word, the deed asked about, what it is about): "when did rome fall" is when, fall, rome."""
    found = _ASKED.match(request.low)
    kind, rest = (found["q"], found["rest"]) if found else ("", request.object.lower() or request.low)
    verb = ""
    if kind == "who" and (deed := _DEED.match(rest)):
        verb, rest = deed["verb"], deed["of"]
    elif kind and (last := _LAST_VERB.search(rest)):
        verb, rest = last["verb"], rest[:last.start()]
    rest = re.sub(r"\s+(?:made (?:of|from)|caused by|for|used for|about|like)$", "", rest.strip(" ?.!\"'"))
    return kind, verb, composer_known._TRAILS.sub("", rest)  # noqa: SLF001


#: "who was newton", "when did thatcher resign", "tesla's inventions" ask for somebody; "what is a ford" does not.
_OF_A_PERSON = re.compile(r"^(?:who|(?:when|where|why|how) (?:was|did)|tell me about|what (?:did|was) \w+ (?:do|discover|invent|write|famous|known))\b(?! (?:the|a|an) )")


def _article(request: Request) -> str | None:
    kind, verb, rest = _asked_parts(request)
    article = reference.article(rest, person=_OF_A_PERSON.search(request.low) is not None) if rest and len(rest.split()) <= 7 else None
    if article is None:
        return None
    common = re.search(rf"\b{re.escape(article.title.lower())}\b", article.text)  # "the Sahara" is one place, "the holiday" somebody's
    if rest.startswith("the ") and common and kind.startswith("how") and not verb and not _fitting(sentences(article.text), kind, verb):
        return None  # "how much is the holiday": one holiday, theirs, and no entry on holidays has its price
    if verb or kind in ("why", "when") or kind.startswith("how"):
        return _asked_of(request, article, kind, verb)
    return f"{_shaped(request, article.text)}\n\n{article.credit}"


def _wanted(kind: str, verb: str) -> re.Pattern:
    """What a sentence holds when it answers the question word or the deed."""
    if verb:
        base = re.sub(r"(?<=die)[ds]$|(?<=end)ed$|(?<=start)ed$", "", verb)
        return re.compile(_ENDINGS.get(base, rf"\b{re.escape(verb[:5])}"), re.I)
    return re.compile(r"\bbecause\b|\bcaused?\b|\bdue to\b" if kind == "why" else _MEASURED.get(kind, r"\d"), re.I)


#: What a sentence says beside its figure when it answers the measure asked: "eight miles north" is not how old a place is.
_MEASURED = {
    "how old": r"\b(?:years? (?:old|ago)|billion years|million years|built|founded|formed|BC|BCE|century|dates? (?:from|back))\b",
    "how tall": r"\d.*\b(?:tall|high|height|elevation|above sea)\b|\b(?:tall|high|height|elevation)\b.*\d", "how high": r"\d.*\b(?:tall|high|height|elevation|above sea)\b|\b(?:tall|high|height|elevation)\b.*\d",
    "how deep": r"\d.*\b(?:deep|depth|below)\b|\b(?:depth|deepest)\b.*\d", "how heavy": r"\d.*\b(?:kg|kilograms?|tonnes?|tons?|pounds?|lbs?|grams?)\b|\b(?:mass|weighs?)\b.*\d",
    "how fast": r"\d.*\b(?:per hour|per second|km/h|mph|m/s|kph)\b", "how far": r"\d.*\b(?:km|kilomet\w+|miles?|light.years?|m|met(?:re|er)s?)\b.*\b(?:from|away|apart|between)\b|\b(?:from|distance|away)\b.*\d",
    "how big": r"\d.*\b(?:square|km2|km²|acres?|hectares?|across|wide|diameter|radius|area|long|large)\b|\b(?:area|diameter|size)\b.*\d", "how long": r"\d.*\b(?:long|length|km|kilomet\w+|miles?|years?|days?|hours?|minutes?|weeks?|months?)\b",
}


def _fitting(parts: list[str], kind: str, verb: str) -> list[str]:
    """The sentences that do answer it. A bare "how" is never answered by a number."""
    if kind == "how" and not verb:
        return []
    wanted = _wanted(kind, verb)
    if kind != "when":
        return [p for p in parts if wanted.search(p)]
    dated = [p for p in parts if _YEAR.search(p)]
    return [p for p in dated if wanted.search(p)] or ([] if verb else dated)


def _asked_of(request: Request, article: reference.Article, kind: str, verb: str) -> str:
    """The sentence that answers, first; or, honestly, what the reference has in its place."""
    parts = sentences(article.text)
    fits = _fitting(parts, kind, verb)
    if not fits:
        return f"The built-in encyclopedia is short and does not say {kind or 'that'}. What it has on **{article.title}**:\n\n{article.text}\n\n{article.credit}"
    others = [] if request.brief else [p for p in parts if p != fits[0]][:2]
    return "\n\n".join(x for x in (fits[0], " ".join(others), article.credit) if x)


# --- the way in ----------------------------------------------------------------------


_TO_DO = re.compile(r"^(?:find|work out|calculate|do|use|solve|get|make)\s+", re.I)


def _card(request: Request) -> str | None:
    """A lesson, an explanation or a fact written for the app."""
    for name in ("explain", "facts", "maths") if composer_known.written("explain", request.low) else ("facts", "maths", "explain"):
        if card := composer_known.find(name, request.low, request.object, _TO_DO.sub("", request.object)):
            text = card.get("simple") or _plainer(card["answer"]) if request.simple else card["answer"]
            if card.get("changes"):
                text += "\n\n*That was so when the app shipped, and it can change.*"
            return _briefly(text) if request.brief else text
    return None


def _plainer(text: str) -> str:
    """The opening of a lesson in plainer words, with the harder ones opened up, for someone who asked for it simply."""
    from tessellate.ai import composer_reword

    blocks = [p for p in text.split("\n\n") if p.strip() and not p.startswith(("#", "|", "```"))]
    if blocks and (blocks[0].rstrip().endswith(":") or blocks[0].startswith(("1.", "- "))):
        return "\n\n".join(blocks[:3])  # the steps are the explanation, and are short already
    first = [p for p in blocks if not p.startswith(("1.", "- ")) and not p.rstrip().endswith(":")][:2]
    return composer_reword.simply("\n\n".join(first)) if first else text


def _briefly(text: str) -> str:
    first = next((p for p in text.split("\n\n") if p.strip() and not p.startswith(("#", "|", "- ", "1."))), text)
    return sentences(first)[0] if sentences(first) else first


#: "how are you", "what should i do", "what's up": nothing here is a subject to look up.
_NO_SUBJECT = re.compile(
    r"^(?:(?:should|shall|can|could|do|does|did|would|will|are|is|am) )?(?:i|you|u|we|me|it|that|this|they|he|she|up|new|do|next|now|there|time is it|the time|going on|happening|wrong)"
    r"(?: (?:do|doing|say|feel|feeling|think|eat|wear|go|next|now|today|tonight|up to|like|today))*$", re.I)
_OFFICE = re.compile(r"\bwho(?:'?s| is| are)? (?:the )?(?:current |new )?(?:prime minister|president|king|queen|monarch|chancellor|premier|pope|mayor|ceo|head|leader|governor|champions?)\b", re.I)
OFFICE_NOW = "Who holds it changes, and I have no live source to name them from. Turn on [web search](#/settings/websearch) and I'll look it up."


def _subject(request: Request) -> Request | None:
    """The request with the word or thing asked about as its object; None when nothing here is a subject to look up."""
    if request.act not in ("teach", "define", "what", "solve", "advise", "") or len(request.given.split()) > 3:
        return None
    if request.given and request.act == "define":  # a quoted word is the word asked about
        request = replace(request, low=f"{request.low} {request.given.lower()}", object=request.given, given="")
    return None if request.given or _NO_SUBJECT.match(request.object.lower().strip(" ?.!")) else request


#: "who is", "which", "how many": never a question about what a word means.
_NOT_A_WORD = re.compile(r"^(?:when|where|which|who|whose|how|did|do|does|is|are|was|were|has|have|can|find|show|what (?!is\b|are\b|was\b|were\b|s\b|does\b))", re.I)
#: How a day or a piece of work stands: "what is due" is about what the person has on, not about the word.
_STANDING = frozenset("due new left next open done overdue late pending planned missing urgent important happening on coming recent changed free booked owed unread".split())
_WHEN = re.compile(r"(?:today|tonight|tomorrow|yesterday|(?:this|next|last) \w+|(?:mon|tues|wednes|thurs|fri|satur|sun)day)", re.I)
_PERSONAL = re.compile(r"\b(?:you|your|yours|my|mine|our|ours|i|me)\b", re.I)


def _looked_up(request: Request) -> str | None:
    """The encyclopedia, then the dictionary: only for a thing in the world, never one of the person's own."""
    said = request.object.lower().strip(" ?.!\"'")
    if _PERSONAL.search(said) or _WHEN.fullmatch(said) or said in _STANDING or re.match(r"(?:find|show|open|which)\b", request.low) or _ones_own(request):
        return None
    found = _article(request)
    if found and _OFFICE.search(request.low):
        return f"{OFFICE_NOW}\n\n{found}"
    if found or request.act == "advise":  # "how do i backup" asks for a way, not the word
        return found
    return None if _NOT_A_WORD.match(request.low) else studied(said) or meaning(said)


def _ones_own(request: Request) -> bool:
    """"the boiler", "the dentist": one in particular, so the person's own; "the moon" has an article that says "the" too."""
    named = re.search(r"\bthe (\w+)[ ?.!]*$", request.low)
    if not named or re.match(r"(?:define|what|how|why|explain|meaning)\b", request.low):
        return False
    article = reference.article(named[1])
    return article is None or not re.match(rf"the {re.escape(named[1])}\b", article.text, re.I)


def about(request: Request) -> str:
    """What an encyclopedia answer is about, for finding it in the notes: "when does the marathon start" is about the marathon."""
    return _asked_parts(request)[2] or request.object


def loose(request: Request) -> bool:
    """Whether any note naming the subject answers better: one word asked of openly ("tell me about Tom", "who is Doug",
    "when is the exam") is likely someone's own; "what is", "explain" and "define" ask what the world means by it."""
    if composer_known.written("facts", request.low) is not None:  # "how old is the sun" is asked of the one sun, whatever the garden notes say of it
        return False
    return not re.match(r"(?:what(?:'?s| is| are| was| were| does| do)|define|definition|meaning|explain|teach|describe|how (?:do|does|did|is|are)|why|help me understand)\b", request.low) and len(composer_known.plain(request.object).split()) < 2


def _of_a_word(request: Request) -> bool:
    return request.act == "define" or any(p.search(request.low) for p in (_STANDS, _SAME_WORDS, _OPPOSITE)) or _stronger(request.low) is not None


def answer(asked: Request) -> str | None:
    request = _subject(asked)
    if request is None:
        return None
    if _of_a_word(request) and not composer_known.asked_exactly("explain", request.low):
        if made := _word(request):
            return made
    if made := _nation(request) or _card(request):
        return made
    return _looked_up(request) if request.act else None
