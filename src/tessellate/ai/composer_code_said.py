"""Formulas, commands and styles built from what the ask names: its columns, cells, endings, sizes and states (L-chat-8402).

"add up column B only where column A says food" is a SUMIF on those two columns, and "make text go bold on hover" is a
`:hover` rule with `font-weight`. Nothing here is a stored answer: each piece is put together from the words said, and an
ask that leaves a part out is not taken.
"""

from __future__ import annotations

import re

from tessellate.ai.composer_draft_letters import Ask
from tessellate.core.calendar_words import DAYS_IN

_SHEET = re.compile(r"\b(?:excel|spreadsheets?|google sheets?|sheets|formula|numbers app|libreoffice|calc)\b")
_NEVER = re.compile(r"\b(?:python|pandas|sql|javascript|my notes?|notebook)\b")
_CELL = re.compile(r"\b([a-z]{1,2}\d{1,4})\b")
_RANGE = re.compile(r"\b([a-z]{1,2}\d{1,4}) ?(?::|to|through|-) ?([a-z]{1,2}\d{1,4})\b")
_LETTER = re.compile(r"\b(?:column|col|columns) ([a-z])\b|\b(?:in|of|from|and|where|if|when|for|up|sum|total|count) ([b-z])\b(?! \w+ (?:of|in) )")

#: What a column has to say, and how a formula writes it.
_WHERE = re.compile(
    r"\b(?:column|col|where|if|when|only)\b.*?\b(?P<col>[a-z]) (?:(?P<not>is ?n'?t|is not|does ?n'?t (?:say|equal|contain)|not) |(?:is|says?|equals?|=|contains?|has|reads?|are|matches) ?)+(?P<sign>(?:greater|more|bigger|higher|larger|less|smaller|lower|fewer) than|over|above|under|below|at least|at most|before|after|the word|the text)? ?(?P<what>[\"'“”]?[\w£$€.,%/ -]{1,30}?[\"'“”]?)(?:$|[,.;?]| (?:in|and|then|using|with|please|on)\b)", re.I)
_SIGNS = (("at least", ">="), ("at most", "<="), ("greater|more|bigger|higher|larger|over|above|after", ">"), ("less|smaller|lower|fewer|under|below|before", "<"))

#: The sum to do, by the words for it: (words, function alone, function with a condition).
_SUMS = (
    (r"\b(?:average|mean)\b", "AVERAGE", "AVERAGEIF"),
    (r"\b(?:count|how many|number of)\b", "COUNT", "COUNTIF"),
    (r"\b(?:highest|largest|biggest|maximum|max)\b", "MAX", "MAXIFS"),
    (r"\b(?:lowest|smallest|minimum|min)\b", "MIN", "MINIFS"),
    (r"\b(?:add|adds|adding|sum|total|totals|totalling|tot up)\b", "SUM", "SUMIF"),
)


def _sign(said: str) -> str:
    return next((sign for words, sign in _SIGNS if re.match(words, said)), "")


def _condition(found: re.Match) -> str:
    what = found["what"].strip(" \"'“”")
    number = re.fullmatch(r"[£$€]?([\d.,]+)%?", what)
    value = number[1].replace(",", "") if number else what
    sign = _sign(found["sign"] or "") or ("<>" if found["not"] else "")
    return f'"{sign}{value}"' if sign or not number else value


def _letters(low: str) -> list[str]:
    return list(dict.fromkeys((a or b).upper() for a, b in _LETTER.findall(low)))


def _fenced(formula: str, told: str) -> str:
    return f"Formula:\n\n```\n{formula}\n```\n\n{told}\n\nIt works the same in Excel and Google Sheets."


#: "cells greater than 50 in column D": the condition first, on the column itself.
_WORTH = re.compile(r"\b(?:cells?|numbers?|values?|rows?|entries|figures) (?:that are |which are )?(?P<sign>(?:greater|more|bigger|higher|larger|less|smaller|lower|fewer) than|over|above|under|below|at least|at most) (?P<n>[\d.,]+)")


def _with_worth(low: str, does: tuple[str, str, str]) -> str | None:
    """A sum over the cells of one column that pass a figure."""
    found, letters = _WORTH.search(low), _letters(low)
    if not found or len(letters) != 1 or does[2].endswith("IFS"):
        return None
    test = f'"{_sign(found["sign"])}{found["n"].strip(",.")}"'
    verb = {"COUNTIF": "counts", "SUMIF": "adds up", "AVERAGEIF": "averages"}[does[2]]
    return _fenced(f"={does[2]}({letters[0]}:{letters[0]}, {test})", f"It {verb} the cells in column {letters[0]} that are {found['sign']} {found['n'].strip(',.')}.")


def _with_condition(low: str, does: tuple[str, str, str]) -> str | None:
    found = _WHERE.search(low)
    if not found or re.match(r"(?:not )?(?:empty|blank)", found["what"].strip()):
        return None
    test, condition = found["col"].upper(), _condition(found)
    told = f"column {test} {'meets' if condition.startswith(chr(34) + '<') or condition.startswith(chr(34) + '>') else 'says'} {condition}"
    if does[2] == "COUNTIF":
        return _fenced(f"=COUNTIF({test}:{test}, {condition})", f"It counts the rows where {told}.")
    over = next((c for c in _letters(low) if c != test), "")
    if not over:
        return None
    verb = {"SUMIF": "adds up", "AVERAGEIF": "averages", "MAXIFS": "finds the largest of", "MINIFS": "finds the smallest of"}[does[2]]
    if does[2].endswith("IFS"):
        return _fenced(f"={does[2]}({over}:{over}, {test}:{test}, {condition})", f"It {verb} column {over}, looking only at rows where {told}.")
    more = "\n\nFor more than one condition, use `SUMIFS`, which takes the column to add first." if does[2] == "SUMIF" else ""
    return _fenced(f"={does[2]}({test}:{test}, {condition}, {over}:{over})", f"It {verb} column {over}, but only on rows where {told}.{more}")


def _summed(low: str) -> str | None:
    does = next((s for s in _SUMS if re.search(s[0], low)), None)
    if not does or re.search(r"\bhow (?:many times|often) (?:each|every)\b|\beach \w+ appears\b", low):  # one count a value, not one of the column
        return None
    if made := _with_worth(low, does) or _with_condition(low, does):
        return made
    return _over_a_block(low, does, _letters(low))


def _over_a_block(low: str, does: tuple[str, str, str], letters: list[str]) -> str | None:
    """The sum over a whole column, or over the cells named by their corners."""
    if not letters and re.search(r"\b(?:a|the|my|whole|entire) (?:\w+ )?column\b", low) and not re.search(r"\b(?:if|where|only|that|which|when)\b", low):
        made = _summed(f"{low} column b")
        return made and made.replace("\n\nIt works", " Change B to the letter of your column.\n\nIt works")
    between = _RANGE.search(low)
    area = f"{between[1]}:{between[2]}".upper() if between else f"{letters[0]}:{letters[0]}" if letters else ""
    if not area:
        return None
    if does[1] == "COUNT":
        return _counted(low, area)
    verb = {"SUM": "adds up", "AVERAGE": "averages", "MAX": "finds the largest number in", "MIN": "finds the smallest number in"}[does[1]]
    return _fenced(f"={does[1]}({area})", f"It {verb} {area}. Put it in a cell outside that column, or it would count itself.")


def _counted(low: str, area: str) -> str:
    """Which cells are to be counted: every one that is filled, the blank ones, or each value once."""
    if re.search(r"\b(?:unique|different|distinct)\b", low):
        return _fenced(f"=COUNTA(UNIQUE({area}))", f"It counts each different value in {area} once. A blank cell counts as one more, so give it the exact rows if there are gaps.")
    if re.search(r"\b(?:not|n'?t|non)[ -]?(?:empty|blank)\b|\bfilled\b|\bhave (?:something|anything|text|a value)\b", low):
        return _fenced(f"=COUNTA({area})", f"It counts every cell in {area} that has anything in it. `COUNT` would count numbers only, and `COUNTBLANK` the empty ones.")
    if re.search(r"\b(?:empty|blank)\b", low):
        return _fenced(f"=COUNTBLANK({area})", f"It counts the empty cells in {area}. Give it exact rows, such as {area[0]}2:{area[0]}100, or it counts to the end of the sheet.")
    return _fenced(f"=COUNTA({area})", f"It counts every cell in {area} that isn't empty; use `COUNT` for numbers only.")


def _joined(low: str, cells: list[str]) -> str | None:
    if len(cells) < 2 or not re.search(r"\b(?:join|joins|combine|merge|concat\w*|put together|together|full name)\b", low):
        return None
    between = " "
    if re.search(r"\bcomma\b", low):
        between = ", "
    elif re.search(r"\b(?:dash|hyphen)\b", low):
        between = "-"
    elif re.search(r"\b(?:no|without (?:a |any )?)(?:space|gap)s?\b", low):
        between = ""
    link = f'&"{between}"&' if between else "&"
    ways = f'`=TEXTJOIN("{between}", TRUE, {", ".join(cells)})` does the same and leaves out any that are empty.'
    return _fenced(f"={link.join(cells)}", f"`&` sticks text together, and what is in quotes goes between. {ways}")


def _changed(low: str, cells: list[str]) -> str | None:
    if len(cells) < 2:
        return None
    a, b = cells[0], cells[1]
    if re.search(r"\bpercent(?:age)? (?:change|increase|decrease|difference|growth)\b|% (?:change|increase|decrease)", low):
        return _fenced(f"=({b}-{a})/{a}", f"It takes {a} as the old figure and {b} as the new one. Format the cell as a percentage.")
    if re.search(r"\bpercent(?:age)?\b", low):
        return _fenced(f"={a}/{b}", f"It gives {a} as a share of {b}. Format the cell as a percentage.")
    if re.search(r"\b(?:days|weeks|months|years) between\b", low):
        unit = re.search(r"\b(days|weeks|months|years) between\b", low)[1]
        formula = {"days": f"={b}-{a}", "weeks": f"=({b}-{a})/7", "months": f'=DATEDIF({a}, {b}, "m")', "years": f'=DATEDIF({a}, {b}, "y")'}[unit]
        return _fenced(formula, f"{a} is the earlier date and {b} the later. If the answer shows as a date, format the cell as a number.")
    return None


def _rounded(low: str, cells: list[str]) -> str | None:
    found = re.search(r"\bround(?:s|ed|ing)?\b(?P<way> up| down)?", low)
    if not found or not cells:
        return None
    places = re.search(r"\b(\d|one|two|three) (?:decimal|dp|d\.p)", low)
    n = {"one": 1, "two": 2, "three": 3}.get(places[1], places[1]) if places else 0
    name = {" up": "ROUNDUP", " down": "ROUNDDOWN"}.get(found["way"] or "", "ROUND")
    return _fenced(f"={name}({cells[0]}, {n})", f"The {n} is how many decimal places to keep.")


def formula(low: str) -> str | None:
    """A spreadsheet formula on the columns and cells that were named."""
    if not _SHEET.search(low) or _NEVER.search(low):
        return None
    apart = re.search(r"\bpercent|% |\bbetween\b", low)  # "from B2 to C2" is an old figure and a new one here, not a block of cells
    cells = [] if _RANGE.search(low) and not apart else [c.upper() for c in dict.fromkeys(_CELL.findall(low))]
    return _joined(low, cells) or _changed(low, cells) or _rounded(low, cells) or _summed(low)


# --- finding files ---------------------------------------------------------------------

_FIND = re.compile(r"\b(?:find|list|show|delete|remove|search for|count)\b.*\bfiles?\b")
_SHELL = re.compile(r"\b(?:bash|terminal|shell|linux|unix|ubuntu|mac(?:os)?|command(?: line)?|find command)\b")
_AGE = re.compile(r"\b(?P<way>older than|not (?:changed|modified|touched) in|over|more than|newer than|(?:changed|modified|edited|created) (?:in|within) (?:the )?(?:last|past)|from the (?:last|past)|(?:in|within) the (?:last|past)|less than) (?P<n>\d+|an?|one|two|three|six)? ?(?P<unit>minute|hour|day|week|month|year)s?\b(?: old| ago)?")
_SIZE = re.compile(r"\b(?P<way>bigger|larger|over|more|above|smaller|under|less|below)(?: than)? (?P<n>\d+) ?(?P<unit>kb|mb|gb|k|m|g)\b")
_ENDING = re.compile(r"(?<!\w)(?:\*?\.)([a-z0-9]{1,5})\b|\b(pdf|jpe?g|png|txt|csv|log|mp[34]|zip|py|js|html|json|md) files?\b")
_FOLDER = re.compile(r"(?<!\w)(~?/[\w./-]+|~)(?!\w)|\bin (?:my |the )?(downloads|documents|desktop|pictures|home) folder\b")
_NUMBERS = {"a": 1, "an": 1, "one": 1, "two": 2, "three": 3, "six": 6}


def _aged(found: re.Match) -> tuple[str, str]:
    n = int(found["n"]) if (found["n"] or "").isdigit() else _NUMBERS.get(found["n"] or "one", 1)
    old = re.match(r"older|not|over|more", found["way"])
    sign, unit = "+" if old else "-", found["unit"]
    test = f"-mmin {sign}{n * (60 if unit == 'hour' else 1)}" if unit in ("minute", "hour") else f"-mtime {sign}{n * DAYS_IN[unit]}"
    return test, f"`{test}` is last changed {'more' if old else 'less'} than {n} {unit}{'s' * (n != 1)} ago"


def files(low: str) -> str | None:
    """A `find` command for the ending, age, size and folder that were named."""
    if not _SHELL.search(low) or not _FIND.search(low) or re.search(r"\b(?:powershell|windows|cmd)\b", low):
        return None
    tests, told = _tests(low)
    if not tests:
        return None
    where = _FOLDER.search(low)
    folder = "." if not where else where[1] or ("~" if where[2] == "home" else f"~/{where[2].capitalize()}")
    line = f"find {folder} -type f {' '.join(tests)}"
    here = "`.` is the folder you are in, and everything below it" if folder == "." else f"It looks in {folder} and everything below it"
    return _run(low, line, f"{here}; {', '.join(told)}.")


def _run(low: str, line: str, told: str) -> str:
    """The command on its own, or with what is to be done to the files it finds."""
    if re.search(r"\b(?:delete|remove)\b", low):
        return f"```bash\n{line}          # look first\n{line} -delete  # then remove them\n```\n\n{told} Run the first line and read the list, because a deleted file doesn't go to the bin."
    if re.search(r"\b(?:count|how many)\b", low):
        return f"```bash\n{line} | wc -l\n```\n\n{told} `wc -l` counts the lines, one a file."
    return f"```bash\n{line}\n```\n\n{told} Add `-ls` to see sizes and dates, or `-delete` once the list is right."


def _tests(low: str) -> tuple[list[str], list[str]]:
    """What the files must be, as `find` writes it, and each in words."""
    tests, told = [], []
    if ending := _ENDING.search(low):
        tests.append(f'-name "*.{ending[1] or ending[2]}"')
        told.append(f"`-name` takes the ending, .{ending[1] or ending[2]}")
    if size := _SIZE.search(low):
        n, unit = size["n"], {"k": "k", "m": "M", "g": "G"}[size["unit"][0]]
        tests.append(f"-size {'+' if re.match('bigger|larger|over|more|above', size['way']) else '-'}{n}{unit}")
        told.append(f"`-size` is {'over' if tests[-1][6] == '+' else 'under'} {n} {size['unit'].upper()}")
    elif aged := _AGE.search(low):
        test, says = _aged(aged)
        tests.append(test)
        told.append(says)
    if re.search(r"\bempty\b", low):
        tests.append("-empty")
        told.append("`-empty` is nothing inside")
    return tests, told


# --- styles ----------------------------------------------------------------------------

_COLOURS = "red|blue|green|yellow|orange|purple|pink|black|white|grey|gray|brown|teal|navy|gold|cyan|magenta"
_STYLES: tuple[tuple[str, str], ...] = (
    (r"\bbold(?:er)?\b", "font-weight: bold;"),
    (r"\bitalics?\b", "font-style: italic;"),
    (r"\bunderlined?\b(?!.*\b(?:remove|no)\b)", "text-decoration: underline;"),
    (r"\b(?:remove|no|without|get rid of) (?:the |an? )?underlines?\b", "text-decoration: none;"),
    (r"\b(?:uppercase|all caps|capitals)\b", "text-transform: uppercase;"),
    (r"\bround(?:ed)?(?: the)? corners?\b|\bcorners? round", "border-radius: 8px;"),
    (r"\b(?:a )?(?:drop |box )?shadow\b", "box-shadow: 0 2px 8px rgb(0 0 0 / 0.25);"),
    (r"\b(?:fade|fades|transparent|see[- ]through|half[- ]visible)\b", "opacity: 0.6;"),
    (r"\b(?:bigger|grow|grows|larger|zoom|scale up)\b", "transform: scale(1.05);"),
    (r"\b(?:hide|hidden|disappear|invisible)\b", "display: none;"),
    (r"\bcent(?:re|er)(?:ed)?(?: the)? text\b|\btext (?:in the )?cent(?:re|er)", "text-align: center;"),
    (r"\b(?:hand|pointer) cursor\b|\bcursor\b.*\b(?:hand|pointer)\b", "cursor: pointer;"),
    (r"\bfull[- ]width\b|\bfill the width\b", "width: 100%;"),
)
_STATES = ((r"\b(?:hover(?:ed|ing|s)?|mouse (?:is )?over|mouseover|point(?:ing|ed)? at)\b", ":hover"), (r"\b(?:focus(?:ed)?|tabbed to)\b", ":focus-visible"), (r"\b(?:while (?:it'?s )?(?:click|press)ed|when (?:click|press)ed|active)\b", ":active"),
           (r"\bfirst (?:one|item|child|row)\b", ":first-child"), (r"\blast (?:one|item|child|row)\b", ":last-child"), (r"\b(?:every other|alternate|even) (?:row|line|item)\b", ":nth-child(even)"))
_THINGS = ((r"\bbuttons?\b", "button"), (r"\blinks?\b", "a"), (r"\b(?:images?|pictures?|photos?)\b", "img"), (r"\b(?:headings?|titles?)\b", "h1"), (r"\bparagraphs?\b", "p"), (r"\brows?\b", "tr"), (r"\b(?:inputs?|text box(?:es)?)\b", "input"), (r"\b(?:list )?items?\b", "li"), (r"\b(?:card|box|div)s?\b", ".box"))


def _looks(low: str) -> list[str]:
    """A line of CSS for each look that was said."""
    lines = [rule for words, rule in _STYLES if re.search(words, low)]
    if any(rule == "text-decoration: none;" for rule in lines):
        lines = [rule for rule in lines if rule != "text-decoration: underline;"]
    if colour := re.search(rf"\b(?P<behind>(?:background|bg)(?: colou?r)?\b.*?)?\b(?P<name>(?:(?:light|dark) ?)?(?:{_COLOURS}))\b(?P<after> background)?", low):
        on_all = colour["behind"] or colour["after"] or re.search(r"\b(?:rows?|lines?)\b", low) and not re.search(r"\btext\b", low)
        lines.append(f"{'background-color' if on_all else 'color'}: {colour['name'].replace(' ', '')};")
    return lines


def _where_it_goes(thing: str, state: str, bold: bool) -> str:
    told = f"Put `class=\"{thing[1:]}\"` on the element, or change `{thing}` to the one you mean." if thing.startswith(".") else f"This is for every `{thing}` on the page; use a class of your own for just one."
    if bold and state == ":hover":
        told += " Bold letters are wider, so the text beside it may shift a little."
    if state == ":hover":
        told += f"\n\nTo ease into it, put `transition: all 0.2s;` on `{thing}` itself."
    return told


def style(low: str) -> str | None:
    """A CSS rule for the look, the thing and the state that were named."""
    if not re.search(r"\bcss\b|\bstylesheet\b", low) or re.search(r"\b(?:what is|what does|what are|explain|difference|vs)\b", low):
        return None
    lines = _looks(low)
    state = next((s for words, s in _STATES if re.search(words, low)), "")
    if not lines or not state and len(low.split()) > 14:
        return None
    thing = next((t for words, t in _THINGS if re.search(words, low)), ".text")
    body = "\n".join(f"  {line}" for line in lines)
    told = _where_it_goes(thing, state, "font-weight: bold;" in lines)
    return f"```css\n{thing}{state} {{\n{body}\n}}\n```\n\n{told}"


_SELECT = re.compile(
    r"^\s*(?:(?:what does|explain)\s+)?(?P<query>select\s+(?P<cols>[\w*, .()]{1,120}?)\s+from\s+(?P<table>\w+)(?:\s+where\s+(?P<where>[^;]{1,160}?))?"
    r"(?:\s+order\s+by\s+(?P<order>\w+)(?P<way>\s+(?:asc|desc))?)?(?:\s+limit\s+(?P<limit>\d+))?)\s*;?(?:\s+(?:do|mean))?\s*\??\s*$",
    re.I,
)
_TEST = re.compile(r"^(?P<col>\w+)\s*(?P<sign>>=|<=|<>|!=|=|>|<| like )\s*(?P<value>'[^']*'|\"[^\"]*\"|[\w.-]+)$", re.I)
_MEANS = {">": "is more than", "<": "is less than", ">=": "is at least", "<=": "is at most", "=": "is", "<>": "is not", "!=": "is not", "like": "matches"}


def explained(said: str) -> str | None:
    """A SELECT typed on its own, or asked about, said in words."""
    found = _SELECT.match(said or "")
    if not found:
        return None
    cols = "every column" if found["cols"].strip() == "*" else f"`{found['cols'].strip()}`"
    lines = [f"That query reads {cols} from the `{found['table']}` table."]
    if found["where"]:
        parts = re.split(r"\s+(and|or)\s+", found["where"].strip(), flags=re.I)
        tests = [t if i % 2 else _TEST.match(t) for i, t in enumerate(parts)]
        if all(tests):
            kept = " ".join(t.lower() if i % 2 else f"`{t['col']}` {_MEANS[t['sign'].strip().lower()]} {t['value']}" for i, t in enumerate(tests))
        else:
            kept = f"`{found['where'].strip()}` is true"
        lines.append(f"It keeps only the rows where {kept}.")
    else:
        lines.append("It has no `WHERE`, so every row comes back.")
    if found["order"]:
        lines.append(f"They come sorted by `{found['order']}`, {'largest or latest' if (found['way'] or '').strip().lower() == 'desc' else 'smallest or earliest'} first.")
    if found["limit"]:
        lines.append(f"At most {found['limit']} rows come back.")
    return " ".join(lines)


def code(ask: Ask) -> str | None:
    """The formula, command or style the ask spells out, or None when it leaves a part out."""
    return formula(ask.low) or files(ask.low) or style(ask.low)
