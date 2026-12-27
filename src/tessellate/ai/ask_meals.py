"""Whether somebody can eat a thing, and what there is to cook.

"Can Marcus eat the pasta" was answered with the last dinner Marcus came to, while the note that says Marcus is allergic
to nuts stood unread. What the notes say a person cannot or does not eat leads here, then what the dish's own note
holds of it. The notes are never read as a clean bill: a dish that names no nuts is "check the labels", not "yes".

"What should I cook tonight" was told no note mentions cook; the recipes the notes hold are the answer."""

from __future__ import annotations

import re
from datetime import datetime

from sqlalchemy.orm import Session

from tessellate.ai import ask_claim, ask_focus, study
from tessellate.core import first_line
from tessellate.core.listing import listed
from tessellate.core.request_words import ASK_LEAD

_END = r"(?: (?:tonight|today|tomorrow|at all|safely|please|for (?:dinner|lunch|tea|breakfast)))*[?.!\s]*$"
_WHO = r"(?P<who>(?!(?:we|you|it|they|he|she|this|that|there)\b)(?:my )?[\w'’-]+(?: (?!eat|have|drink|try)[\w'’-]+)??)"
_THING = r"(?:the |my |our |some |any |a |an )?(?P<thing>[^,?]+?)"
_CAN = tuple(re.compile(ASK_LEAD + form + _END, re.I) for form in (
    rf"(?:can|could|does|should|will|would) {_WHO} (?:(?P<eats>eat|drink)|have|try|be allergic to) {_THING}",
    rf"(?:can|could|should) (?:i|we) (?:give|make|cook|serve|bake|feed|offer) {_WHO} {_THING}",
    rf"(?:is|are|would|will) {_THING}(?: be)? (?:ok|okay|alright|all right|safe|fine|good|suitable)(?: to eat)? for {_WHO}(?: to eat| to have)?",
))
_WHAT = tuple(re.compile(ASK_LEAD + form + _END, re.I) for form in (
    rf"what (?:can|can['’]?t|cannot|does|doesn['’]?t|should|shouldn['’]?t|won['’]?t) {_WHO} (?:not )?eat",
    rf"(?:does|has) {_WHO} (?:have |got )?(?:any )?(?:food )?(?:allerg(?:y|ies)|dietary (?:needs|requirements))",
    rf"(?:is|what is|what['’]s) {_WHO} (?:allergic to|intolerant (?:to|of))(?: anything| any food)?",
    rf"what (?:are|is) {_WHO}['’]s? (?:allerg(?:y|ies)|dietary (?:needs|requirements)|diet)",
))
_COOK = re.compile(ASK_LEAD + r"(?:what|which)(?: (?:recipe|meal|dish))? (?:should|could|can|shall|might|do) (?:i|we) (?:cook|make for (?:dinner|lunch|tea|supper)|have for (?:dinner|tea|supper))" + _END, re.I)
_RECIPES = re.compile(ASK_LEAD + r"(?:what recipes (?:do i have|have i (?:got|saved))|(?:show|list)(?: me)? my recipes)" + _END, re.I)

#: What a line says of what somebody can eat, and what is ruled out by it.
_RULED = re.compile(
    r"\b(?:allerg(?:ic|y|ies)(?: to)?|intolerant (?:to|of)|intolerance (?:to|of)|(?:can['’]?t|cannot|can not|does ?n['’]?t|does not|do not|don['’]?t|won['’]?t|never|must not|mustn['’]?t) (?:eats?|have|drinks?|touch(?:es)?))"
    r"\s*:?\s*(?P<what>[^.;!?\n]+)", re.I)
_DIET = re.compile(r"\b(?P<diet>vegetarian|vegan|pescatarian|coeliac|celiac|halal|kosher|lactose[- ]intolerant|dairy[- ]free|gluten[- ]free|nut[- ]free)\b", re.I)
_NO_MORE = re.compile(r"\b(?:no longer|not|isn['’]?t|stopped being|used to be|grew out of)\b(?=[^.;]{0,25}\b(?:allerg|intoleran|vegetarian|vegan|pescatarian|coeliac|celiac))", re.I)
_MEAT = "meat beef lamb pork ham bacon chicken turkey duck sausage chorizo salami pancetta prosciutto mince steak gelatine gelatin lard"
_FISH = "fish salmon tuna cod haddock mackerel sardine anchovy trout prawn shrimp crab lobster mussel clam squid oyster scallop"
_DAIRY = "dairy milk butter cheese cream yoghurt yogurt parmesan mozzarella cheddar feta ghee custard"
_GLUTEN = "gluten wheat flour bread pasta spaghetti penne lasagne macaroni noodle couscous bulgur barley rye cracker breadcrumb pastry cake biscuit beer soy"
_NUTS = "nut peanut almond walnut cashew pecan hazelnut pistachio macadamia satay marzipan praline nutella pesto frangipane"
_EGGS = "egg mayonnaise meringue omelette quiche"
_SHELLS = "shellfish prawn shrimp crab lobster mussel clam oyster scallop"
#: What a word of a diet or an allergy rules out.
_HOLDS = {
    "nut": _NUTS, "peanut": "peanut satay", "dairy": _DAIRY, "lactose": _DAIRY, "milk": _DAIRY, "gluten": _GLUTEN, "wheat": _GLUTEN, "coeliac": _GLUTEN, "celiac": _GLUTEN,
    "egg": _EGGS, "fish": _FISH, "shellfish": _SHELLS, "seafood": _FISH, "meat": _MEAT, "sesame": "sesame tahini hummus halva", "vegetarian": f"{_MEAT} {_FISH}", "pescatarian": _MEAT,
    "vegan": f"{_MEAT} {_FISH} {_DAIRY} {_EGGS} honey", "halal": "pork ham bacon lard wine beer", "kosher": "pork ham bacon lard prawn shrimp crab lobster", "soya": "soy soya tofu tempeh edamame", "soy": "soy soya tofu tempeh edamame",
}
_FOODS = frozenset(" ".join(_HOLDS.values()).split())
_STEPS = re.compile(r"\b(?:fry|simmer|bake|boil|roast|grill|steam|poach|knead|marinate|whisk|toss|chop|preheat|drain|season|saute|sauté|stir|serves \d+)\b", re.I)
_ITS_WORDS = frozenset("recipe note dish meal".split())
MOST = 6


def _plain(word: str) -> str:
    """A food said as one: "nuts" and "nut", "anchovies" and "anchovy"."""
    low = word.casefold()
    if low.endswith("ies") and len(low) > 4:
        return low[:-3] + "y"
    return low[:-2] if low.endswith(("shes", "ches", "xes")) else low[:-1] if low.endswith("s") and not low.endswith("ss") else low


#: "Coconut milk" is no dairy and "gluten-free pasta" no gluten: the second word is not what it says alone.
_NOT_ITSELF = re.compile(
    r"\b(?P<first>coconut|oat|almond|soya?|rice|cashew|peanut|nut|cocoa|shea|vegan|vegetarian|plant|dairy[- ]free|gluten[- ]free|egg[- ]free|nut[- ]free|corn|butter)"
    r"[- ](?:milk|butter|cream|cheese|yoghurt|yogurt|pasta|spaghetti|flour|bread|noodles?|crackers?|sausages?|mince|mayonnaise|squash|beans?)\b", re.I)
_FREE = re.compile(r"\b\w+[- ]free\b", re.I)


def _foods(text: str) -> list[str]:
    """The words of a text that may name a food, each said as one."""
    return [_plain(w) for w in re.findall(r"[^\W\d_]+", _FREE.sub(" ", _NOT_ITSELF.sub(lambda m: "beans" if m["first"].casefold() == "butter" else m["first"], text)))]


def _named(who: str) -> re.Pattern:
    if who in ("i", "me"):
        return re.compile(r"\bI(?:['’]?m)?\b")
    return re.compile(rf"\b{re.escape(re.sub(r'^my ', '', who))}\b", re.I)


def _rules(sentence: str) -> set[str]:
    """The foods a line rules out, or an empty set for a line that rules out none."""
    if _NO_MORE.search(sentence):
        return set()
    said = [_plain(re.split(r"[- ]", m["diet"])[0]) for m in _DIET.finditer(sentence)]
    for found in _RULED.finditer(sentence):
        said += [w for w in _foods(re.split(r"\b(?:but|so|and (?:is|has|loves?|likes?)|because|since)\b", found["what"], maxsplit=1)[0]) if len(w) > 2 and w not in ("and", "any", "anything", "all", "the", "food")]
    return {food for word in said for food in (word, *_HOLDS.get(word, "").split())}


def _said_of(notes: list, who: str) -> list[tuple[int, str, str, set[str]]]:
    """(note id, content, line, foods ruled out) of each line that says what the person cannot eat, the newest note first."""
    named = _named(who)
    found = [(i, content, s, foods) for i, content, _, sentences in notes for s in sentences if named.search(s) and (foods := _rules(s))]
    return sorted(found, key=lambda f: -f[0])


def _is_recipe(content: str) -> bool:
    named = bool(re.match(r"[^\n]*\brecipe\b[^\n]*\n+\s*\S", content.strip(), re.I))
    return named or len({m[0].casefold() for m in _STEPS.finditer(content)}) >= 3


def _dish(notes: list, thing: str) -> tuple[int, str] | None:
    """The note that is the dish asked of: its recipe by name."""
    asked = set(_foods(thing)) - _ITS_WORDS
    of = [(i, content) for i, content, _, _ in notes if asked and _is_recipe(content) and asked <= set(_foods(first_line.of(content)))]
    return max(of, default=None)


def _link(note_id: int, content: str, line: str = "") -> str:
    """The note by name; one named by the line just quoted is "your note"."""
    name = study.note_title(content, size=60) or "your note"
    return f"[{'your note' if line and name.rstrip('.…') in line else name}](#/notes/{note_id})"


def _verdict(notes: list, thing: str, foods: set[str]) -> str:
    """What the dish holds of the foods ruled out, as far as its note says."""
    dish = _dish(notes, thing)
    title = set(_foods(first_line.of(dish[1]))) if dish else set()
    held = [w for w in dict.fromkeys(_foods(dish[1])) if w in foods - title] if dish else []
    if held:
        return f"So not as it is written: {_link(*dish)} has {listed(held[:4])} in it."
    if any(w in foods for w in _foods(thing)):
        return f"So not the {thing}." if dish else f"So not {thing}."
    if dish is None:
        return f"Your notes don't say what is in the {thing}, so check first."
    return f"{_link(*dish)} names nothing of the kind, but it may not list everything, so check the labels."


#: A time or a circumstance where the food should be.
_WHEN_NOT_WHAT = re.compile(r"(?:after|before|while|whilst|when|during|with|without|on|if|at|in|for|until)\b", re.I)


def _no_food(notes: list, asked: re.Match, thing: str) -> bool:
    """"Can Marcus have Friday off" is no question of food, nor "can I drink after a jab"."""
    if _WHEN_NOT_WHAT.match(thing):
        return True
    return bool(thing) and not (asked.groupdict().get("eats") or set(_foods(thing)) & _FOODS or _dish(notes, thing))


def _diet(notes: list, question: str) -> tuple[str, int, str] | None:
    asked = next((m for form in (*_WHAT, *_CAN) if (m := form.match(question))), None)
    if asked is None:
        return None
    who = asked["who"].casefold().removesuffix("'s").removesuffix("’s")
    lines = _said_of(notes, who)
    if not lines:
        return None
    thing = (asked.groupdict().get("thing") or "").strip()
    if _no_food(notes, asked, thing):
        return None
    first = lines[0]
    others = [f for f in lines[1:] if f[2] != first[2]][:1]
    told = " ".join(f"{ask_focus.quoted(s)} ({_link(i, content, s)})." for i, content, s, _ in (first, *others))
    foods = set().union(*(f[3] for f in (first, *others)))
    return " ".join(filter(None, (told, _verdict(notes, thing, foods) if thing else ""))), first[0], asked["who"]


def _to_cook(notes: list, question: str) -> tuple[str, int, str] | None:
    if not (_COOK.match(question) or _RECIPES.match(question)):
        return None
    found = sorted(((i, content) for i, content, _, _ in notes if _is_recipe(content)), key=lambda f: -f[0])
    if not found:
        return None
    if len(found) == 1:
        return f"There is one recipe in your notes: {_link(*found[0])}.", found[0][0], "recipes"
    lines = [f"- {_link(i, content)}" for i, content in found[:MOST]]
    more = f"\n\nAnd {len(found) - MOST} more." if len(found) > MOST else ""
    return f"There are {len(found)} recipes in your notes:\n\n" + "\n".join(lines) + more, found[0][0], "recipes"


def keeps_recipes(session: Session, question: str) -> bool:
    """Whether "what should I cook tonight" is answered from recipes of their own."""
    asked = " ".join((question or "").split())
    return bool(_COOK.match(asked)) and _to_cook(ask_claim.notes(session, lambda _: ()), asked) is not None


def said(session: Session, question: str, now: datetime, words: ask_claim.Words) -> tuple[str, int, str] | None:  # noqa: ARG001
    """(the answer, the note it leads with, what it is about) of a question about what somebody eats or what to cook."""
    asked = " ".join((question or "").split())
    if not any(form.match(asked) for form in (*_CAN, *_WHAT, _COOK, _RECIPES)):
        return None
    notes = ask_claim.notes(session, words)
    return _diet(notes, asked) or _to_cook(notes, asked)
