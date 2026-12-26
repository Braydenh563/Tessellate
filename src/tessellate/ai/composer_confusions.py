"""Words mistaken for one another (your and you're, then and than), told apart by the words either side."""

from __future__ import annotations

import re

_ADJ = r"(?:late|early|far|much|many|big|small|hot|cold|long|short|hard|easy|expensive|slow|fast|tired|busy|good|bad|loud|soon)"
_MORE = r"(?:more|less|better|worse|bigger|smaller|faster|slower|older|younger|higher|lower|longer|shorter|easier|harder|cheaper|taller|rather|other)"
_GOING = r"(?:going|coming|doing|being|getting|making|taking|leaving|trying|looking|welcome|not|so|very|the best|right|wrong|gonna)"
_BASE = r"(?:go|be|see|get|do|make|take|come|have|say|know|find|give|buy|use|leave|try|help|ask|tell|keep|meet|eat|play|read|write)"
_THINGS = r"(?:keys?|phone|bag|car|house|money|bill|meal|wallet|coat|shoes|work|own|mind|job|seat|ticket|turn|food|room|dog|cat|kids|name|email|order|way|time|friends?|family|flat|team|deposit|homes?|jobs|parents|children|names|keys)"

#: (pattern, the word to put): the group "w" is the word that is wrong.
_RULES: tuple[tuple[re.Pattern, str], ...] = tuple((re.compile(p, re.I), right) for p, right in (
    (rf"\b(?P<w>your)\b(?= {_GOING}\b(?! \w+ (?:is|was|are)\b))", "you're"),
    (rf"\b(?:loose|lose|lost|leave|bring|take|need|forget|find|have|get|for|with|of|in|on) (?P<w>you)\b(?= {_THINGS}\b)", "your"),
    (r"\b(?:to|will|would|could|might|may|can|don't|didn't|never|you'll|i'll|going to|gonna) (?P<w>loose)\b(?= (?:your|you|my|the|his|her|our|their|there|it|them|weight|interest|track|a|any|sight|touch|out)\b)", "lose"),
    (r"\b(?:over|right|out|up|down|in|go|went|goes|been|stay|sit|stand|put it|leave (?:it|them)|leave (?:it|them) over) (?P<w>their|they're)\b(?! (?:own|house|car|heads?)\b)", "there"),
    (rf"\b(?:lose|loose|lost|leave|left|bring|brought|take|took|need|forget|forgot|find|found|have|had|get|got|with|of|and|pay|paid|love|see) (?P<w>there|they're)\b(?= {_THINGS}\b)", "their"),
    (rf"(?:^|(?<=[.!?] )|\b(?:that|think|because|cos|but|and|if) )(?P<w>there|they're) (?={_THINGS} (?:is|are|was|were|has|have|had|got|looks?|smells?|needs?)\b)", "their"),
    (r"\b(?P<w>their|they're) (?=(?:is|are|was|were|will be)\b)", "there"),
    (rf"\b(?P<w>to)\b(?= {_ADJ}\b(?! (?:the|a|an|my|your|our|their|his|her)\b))", "too"),
    (rf"\b(?:want|wants|going|need|needs|have|has|like|love|try|able|used) (?P<w>too)\b(?= {_BASE}\b)", "to"),
    (rf"\b{_MORE}(?: \w+)? (?P<w>then)\b(?! (?:we|i) (?:will|can)\b)", "than"),
    (r"\b(?:(?:would|could|might|should) (?:have|of)|will|would|might|may|can|could|it|this|that|to|not) (?P<w>effect(?:ed|s|ing)?)\b(?= (?:it|me|you|us|them|him|her|my|your|our|the)\b)", "affect"),
    (r"\b(?:an?|the|no|any|some|strange|big|huge|side|bad|good|little|an? \w+) (?P<w>affect)(?=s?\b(?: (?:on|of)\b|[.,!?]|$| was| is))", "effect"),
    (r"\b(?P<w>its) (?=(?:a|an|the|not|been|too|very|so|really|just|late|ok|okay|fine|going|getting|hard|still|also|raining|time|to late|got)\b)", "it's"),
    (r"\b(?:wagged|licked|chased|lost|changed|on|in|of|with|and|has|had) (?P<w>it's) (?=(?:tail|own|head|way|place|name|colour|color|size|shape|lid|door|paw|nest)\b)", "its"),
    (rf"\b(?:paid|pay|to|of|for|with|in|on|and|before|after|at|had|was|left) (?P<w>are) (?={_THINGS}\b)", "our"),
    (r"\b(?P<w>untill)\b", "until"),
))


def put_right(text: str) -> tuple[str, list[str]]:
    """(the text with each confused word put right, what changed)."""
    why: list[str] = []
    for pattern, right in _RULES:
        def swap(found: re.Match, right: str = right) -> str:
            wrong = found["w"]
            said = right + wrong[len("effect"):] if right == "affect" else right  # the ending stays
            new = said.capitalize() if wrong[0].isupper() else said
            why.append(f"“{said}”, not “{wrong.lower()}”")
            start, end = found.start("w") - found.start(), found.end("w") - found.start()
            return found[0][:start] + new + found[0][end:]

        text = pattern.sub(swap, text)
    return text, why
