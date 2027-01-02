"""Count the files that read date words or units (CHAT_PLAN "The deterministic
foundation", phase F0, Brief 64).

A reader turns words into a value: a regex pattern (Python string constant or
JS regex literal / new RegExp) that carries a date word or a quantity unit.
A mention is the same word in copy, a help topic or a prompt. The reader count
is the starting ratchet for tests/test_one_reader.py.

    python scratchpad/reader_count.py [--lines] [--mentions] [--json]

Kinds of reader, strongest first:
  pattern  a regex string/literal with a date word or a unit beside a number
  table    a dict/set/list literal of three or more weekday or unit names
  keyword  a membership test or includes() against one date word

The ratchet number is the `pattern` plus `keyword` count outside
ai/recognise.py and entry/timewords.py (the two files allowed to read): a file
that tests a date word and turns it into a window reads, whether or not it
compiles a regex. `table` files are reported beside it, not in it: a table of
weekday or unit words is a stop list or a spelling map unless it carries values.
"""


import ast
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ALLOWED = {"src/tessellate/ai/recognise.py", "src/tessellate/ai/recognise_windows.py", "src/tessellate/ai/recognise_holidays.py", "src/tessellate/ai/recognise_units.py", "src/tessellate/ai/recognise_reminders.py", "src/tessellate/ai/recognise_repeats.py", "src/tessellate/ai/recognise_days.py", "src/tessellate/ai/recognise_questions.py", "src/tessellate/ai/recognise_steps.py", "src/tessellate/entry/timewords.py"}

# Hand verdicts, 2026-10-10 (Brief 64), for the files the scan finds. A new file
# in the scan with no verdict prints "unjudged": judge it, then add it here.
VERDICT = {
    "src/tessellate/ai/composer_money.py": "not a reader: `_SUM` is a mask inside `_IN` that finds where a figure stands in 'sold the bike for £80', to tell money that came in from money paid; no word becomes a value, recognise reads the amounts",
    "src/tessellate/ai/standing_amounts.py": "not a reader: `_AFTER` and `_DROPPED` are masks that end 'cancelled the gym' at a word such as `yesterday`; no word becomes a value there, the day of a price change is read by recognise",
    "src/tessellate/ai/librarian.py": "not a reader: `_NAMES_DAYS` is a mask that tells whether small talk names a day to come, so the prompt states the week ahead; no word becomes a date, window or quantity",
    "src/tessellate/ai/composer_overview.py": "not a reader: `_A_TIME` is a mask that keeps 'my week' from being the subject of a summary; no word becomes a value, recognise reads the window",
    "frontend/js/blend-days.js": "not a reader: a mask over the words the page has just written itself, `2 days ago` said as `2 days late` under Overdue; no word becomes a value",
    "frontend/js/entry-card.js": "not a reader: a mask that cuts a meeting point's own bracket, `(10 min)`, off the card's line; no word becomes a value",
    "frontend/js/contact-brief.js": "not a reader: a mask over the day the page has just written itself, so `Today` stands without `on` in a sentence; no word becomes a value",
    "src/tessellate/ai/ask_meals.py": "not a reader: `tonight`, `today`, `tomorrow` in `_END` are a mask that lets a meal question end in a day word; no word becomes a value",
    "src/tessellate/ai/told_done.py": "not a reader: its day words are masks that cut `today`, `yesterday` off what the person says they did; no word becomes a value",
    "src/tessellate/ai/general_ask.py": "not a reader: `_NEAR_NOW` is a mask that hands a question about a day near now to the notes; no word becomes a value",
    "src/tessellate/ai/composer_offers.py": "not a reader: `today`, `tonight` are masks that cut a day word off a name or an offered question; no word becomes a value, recognise reads the day of a changed reminder",
    "src/tessellate/ai/composer_stands_alone.py": "not a reader: `_ALL_TO_DO` is a mask that tells a question about everything to do (\"what's due today\") from one on the last answer; no word becomes a value, recognise reads the day",
    "src/tessellate/ai/composer_smalltalk.py": 'not a reader: `today`, `this morning` are a mask that tells a day told ("today was long") from a question; no word becomes a value',
    "src/tessellate/ai/told_facts.py": 'not a reader: its day, time and amount words are masks that find which words of a note a told fact replaces; no word becomes a value, recognise reads the day',
    "src/tessellate/ai/promises_guess.py": "not a reader: its patterns are masks that tell a guess ('I reckon it takes two weeks') from a plain line; recognise reads the span and the day",
    "src/tessellate/ai/proofread.py": "not a reader: `yesterday`, `last week` are a mask that finds a past-time word beside a present-tense verb; no word becomes a value",
    "src/tessellate/ai/question_source.py": "not a reader: `_STATE` is a mask that tells a question of what the notebook holds from one about the app; no word becomes a value",
    "src/tessellate/ai/cite_marks.py": "not a reader: `_NOTE_ANY` is a mask that keeps 'note 5 minutes' from being taken as note number 5; no word becomes a date, window or quantity",
    "src/tessellate/ai/query_read.py": "not a reader: its patterns in `_at_an_hour`, `_ago` and `_figures` are masks that tell a part of the day, an age and a count of days from a filter; the part is looked up in calendar_words.DAY_PARTS, sizes in recognise_units.UNITS and windows are read by recognise_windows",
    "src/tessellate/ai/stats_ask.py": "not a reader: `_OF_TIME` is a mask that tells a figure set against a stretch of days from one set against a thing; no word becomes a value",
    "src/tessellate/core/calendar_words.py": "not a reader: the one table of month and day names, for writing dates; recognise reads with it, and no word becomes a value here",
    "src/tessellate/entry/people_names.py": 'not a reader: `_ENDS_THING` is a mask that tells where a name ends ("ring Gen tomorrow"); no word becomes a value',
    "src/tessellate/ai/act_synonyms.py": 'not a reader: `_AT_A_TIME` and `_WITH_SOMEONE` are masks that tell an event ("schedule lunch with Priya on Thursday") from a filing word; no word becomes a value, recognise reads the day and the time',
    "src/tessellate/ai/composer_carry.py": 'not a reader: `_MONEY`, `_ANY_DATE` and `_CALENDAR` are masks that tell a line naming a date or an amount and keep "her tomorrow" a person; no word becomes a value, recognise reads the window',
    "src/tessellate/ai/composer_concise.py": 'not a reader: `_AFTER_DECISION` is a mask that tells which words may follow "make a decision" before it is shortened to "decide"; no word becomes a value',
    "src/tessellate/ai/composer_tidy.py": 'not a reader: `_CALENDAR` and `_DAY_MONTH` are a mask that finds a day or month name to write with its capital; no word becomes a value',
    "src/tessellate/ai/guide_lead.py": 'not a reader: its "what is on Friday" pattern is a mask that hands a question about the notebook to the notes; no word becomes a value, recognise reads the window',
    "src/tessellate/ai/set_acts.py": 'not a reader: `_WINDOW_LEAD` and `_REMINDER_SET` are masks that cut the window off "cancel all reminders for tomorrow"; the cut words are read by recognise',
    "src/tessellate/ai/surface_acts.py": 'not a reader: `_REMEMBER_ME` is a mask that tells what is so of the person from something they did; no word becomes a value',
    "src/tessellate/ai/kept_numbers.py": "not a reader: `_FILLER`, `_ADVICE` and `_COUNTER` are stop lists of words that never name a kept number; times, units and dates are read by recognise_units, recognise and recognise_windows",
    "src/tessellate/ai/ask_shape.py": "not a reader: `_RATE` is a mask that finds the sentence of a note that says how often ('every 12 hours'), which is quoted as written; it turns no word into a date, window or quantity",
    "src/tessellate/ai/composer_day_said.py": "not a reader: split from composer_digest_sentences.py; weekday names and time words for writing a date and saying the person's own words back; its patterns mask words already said and no word becomes a date, relative days are read by recognise",
    "src/tessellate/ai/note_recency.py": "not a reader: `_TIME_AFTER` is a mask so 'last week' is not taken as 'the last N notes'; it turns no word into a value, recognise reads the window",
    "src/tessellate/ai/act_registry.py": "not a reader: `_WHEN` is a lookahead mask telling 'due' as a time from 'due diligence'; it turns no word into a value, recognise reads the window",
    "src/tessellate/ai/when.py": "reader: words to a date or window (resolve, parse_reminder_text, _AGO)",
    "src/tessellate/ai/reminder_parser.py": "reader: parse_relative, 'in 30 mins' to a datetime",
    "src/tessellate/search/query.py": "reader: today, yesterday, this/last week|month|year, 'N units back' to a date range",
    "src/tessellate/ai/notebook_stats.py": "not a reader since Brief 65: weekday names for the busiest-day answer (windows read by recognise)",
    "src/tessellate/api/routes_vision.py": "reader (keyword): _period, 'this week' in text to a date range",
    "src/tessellate/ai/composer.py": "not a reader since ledger row 453: its cue and window patterns are recognise.looks_dated and without_windows",
    "src/tessellate/ai/question_noise.py": "not a reader: hr, hrs, mins in the slang map",
    "src/tessellate/ai/source_check.py": "not a reader: weekday and month names in a stop list of non-names",
    # Brief 65 (F1), 2026-10-10: the readers above delegate to ai/recognise.py.
    "src/tessellate/ai/realise.py": "not a reader: weekday names for writing a date",
    "src/tessellate/ai/utilities.py": "not a reader: weekday names for writing a date (units and date questions read by recognise)",
    "src/tessellate/ai/factgraph.py": "not a reader: time-unit names a count is not (dates, money, durations read by recognise)",
    # Brief 67 (F3), 2026-10-10.
    # 2026-10-12 (the week-start setting): the three first days a week can start on.
    "src/tessellate/api/routes_settings.py": "not a reader: the week_start choices (monday, saturday, sunday) of a setting",
    "src/tessellate/core/config.py": "not a reader: _WEEK_CHOICES, the week_start setting's first-day names to weekday numbers",
    # 2026-10-18 (C06): the answer panel's calculator.
    "frontend/js/reply-kit.js": "not a reader: REPLY_CALC_PAIRS, the unit pair each converter kind opens on; the sum is read by the server",
    "src/tessellate/ai/composer_digest.py": "not a reader: weekday names for writing a date (the digest's day-of-week phrasing); its cue patterns (_AGO, _CASUAL, _ECHO_WORDS, _WEEK_SAID, _SHORTHAND) are masks that pick a phrasing or say the person's own words back, they turn no word into a date, window or quantity; windows and units read by recognise",
    "src/tessellate/ai/composer_digest_cues.py": "not a reader: `RATE` is a mask that tells a bare rate (\"29.50 an hour\") is an amount the way a currency sign does (L-chat-1893); it turns no word into a value, recognise reads the amounts and durations",
    "src/tessellate/core/bare_hours.py": "not a reader: the part-of-day words in `_PART_SAID` are a mask that tells a half of the day already said from one that was guessed; the hour is read by recognise and timewords, which ask this file which half it is in",
    "src/tessellate/ai/composer_kinds.py": "not a reader: `_WHEN` is a mask that tells a time ('everything on tomorrow morning') from a subject, so the ask goes to the reader of windows; no word becomes a value, recognise reads the window",
    "src/tessellate/ai/composer_judge.py": "not a reader: `_OWE` and `_LENT` locate the amount in \"Sam owes me 20 dollars\" and the answer says it back as written (L-chat-945); the regex is a mask for the span, it turns no word into a value, quantity or date",
    "src/tessellate/ai/composer_subject.py": "not a reader: _SET_FOR, moved from the digest with its subjectless rule (L-chat-482), is a mask that keeps \"Booked for 18 December\" from taking a \"You\"; it turns no word into a date, window or quantity",
    "src/tessellate/ai/composer_digest_sentences.py": "not a reader: weekday names for writing a date (the digest's day-of-week phrasing); its cue patterns (_AGO, _CASUAL, _ECHO_WORDS, _WEEK_SAID, _SHORTHAND) are masks that pick a phrasing or say the person's own words back, they turn no word into a date, window or quantity; windows and units read by recognise",
    "src/tessellate/ai/composer_digest_lines.py": "not a reader: weekday names for writing a date (the digest's day-of-week phrasing); its cue patterns (_AGO, _CASUAL, _ECHO_WORDS, _WEEK_SAID, _SHORTHAND) are masks that pick a phrasing or say the person's own words back, they turn no word into a date, window or quantity; windows and units read by recognise",
    "src/tessellate/ai/composer_frame.py": "not a reader: `_WHEN_WORDS` is a mask that keeps a time word out of a name; it turns no word into a value, recognise reads the window",
    "src/tessellate/ai/composer_unplaced.py": "not a reader: `_NOTEBOOK_THINGS` is a mask that tells a question about the notebook's own lists and due items from a lookup; it turns no word into a value, recognise reads the window",
    "src/tessellate/ai/composer_write.py": "not a reader: weekday names for writing a day heading (`_day_heading`); no word becomes a date",
    # 2026-10-26 (grammar K4b): a mask, not a reader. The browser cannot call
    # the recogniser, and nothing here becomes a date, window or quantity.
    "frontend/js/documents-prose-check.js": "not a reader (moved from documents.js in the L335 split): the spellcheck's unit mask, which skips the unit straight after a number (10 min, 5 km) so it is not marked as a misspelling",
    # 2026-10-30 (audit 1029 C21): the slot answerer's day and unit names.
    # 2026-12-21 (CI repair): masks added by the L-chat-742..768 merges, judged.
    "src/tessellate/ai/composer_chips.py": "not a reader: `_DATED` is a mask that tells a line naming a day (so a routine is not one) and `_DIARY` a mask for a diary opening; neither turns a word into a date, window or quantity, the chips' days are read by recognise",
    "src/tessellate/ai/phrasing.py": "not a reader: `NIGHT` is a mask over the assistant's own persona lines (which are true only late); it reads none of the person's words into a date, window or quantity",
    "src/tessellate/ai/composer_aboutme.py": "not a reader: `_NOTE_ANCHOR`, `_SELF` and `_BYE` are masks that tell a question about the person's own notes, a question about the assistant (its age) and a goodbye ('see you tomorrow') from a lookup; they turn no word into a value, recognise reads every window",
    "src/tessellate/ai/composer_read.py": "not a reader: `_WEEKDAYS` and `_MONTH_INDEX` are a mask that keeps day and month names out of a who answer's names, and `_written` reads back the route's own written stamp, never the person's words; recognise reads every window",
    "src/tessellate/ai/composer_slots.py": "not a reader: _WEEKDAYS matches a question's day to a note's written weekday and _UNITS lists a unit's spellings so the note's figure is quoted as written; days are found and judged by recognise (find, names_a_day)",
    "src/tessellate/ai/composer_small.py": "not a reader: `_OLD` is a mask that recognises the request 'show me something old' (its 'from a while ago' is a phrase of that request); it turns no word into a date, window or quantity, the pick is made by resurface from the notes' own stamps",
    "src/tessellate/ai/commands_reminders.py": "not a reader: `_BEFORE_TAIL` (moved from commands.py in the L-world-class-914 carve) is a mask that finds a time tail with nothing it is before, \"the day before\", so the reminder asks for the day; no word becomes a value, and the time is read by when, which delegates to recognise",
    "src/tessellate/ai/commands.py": "not a reader: _TIME_FIRST, the words that open a reminder's time part (weekday words included), to split it from the task; the date is read by when, which delegates to recognise; `_BARE_CALL` is a mask that tells call mum from call mum tomorrow so a bare call is asked when, and the time words after it go to when unread",
    # 2026-11-11 (composer batch 2): patterns from other sessions' work, judged.
    "src/tessellate/ai/composer_remark.py": "not a reader: `_TIMED` is a mask that tells a remark which names a time (an appointment to ask about) from small talk, and `_WORK_NOUN`, `_WISH_NAMED` and the weather words are stop lists for a social reply; no word becomes a date, window or quantity",
    "src/tessellate/ai/insights.py": "not a reader: `_UNSAID` is a mask of the small words that may stand before a plan's verb (\"still need to\", \"tomorrow going to\"), so a plan with no subject is the writer's; it turns no word into a date, window or quantity",
    "src/tessellate/ai/composer_reminder_rank.py": "not a reader: `_REMINDERS_TOO` is a mask that tells a question about a day or a to-do, which reminders answer, from a question of fact, which the notes do; it turns no word into a value, recognise reads the window",
    "src/tessellate/ai/composer_story.py": "not a reader: `_LEAD` is a mask that strips the time lead a per-note line starts with because the paragraph says its own, and `_QUOTED_RELATIVE` a mask that spots a quote saying today or tonight so the plain lines pin the day; recognise reads every window",
    "src/tessellate/ai/parity_acts.py": "not a reader: `_REMINDERS` and `_REMINDERS_FROM` are a mask that cuts the time part off 'make reminders from the Harbor note for tomorrow'; the cut words go to when unread",
    "src/tessellate/ai/study.py": "not a reader: `_WHEN` is a mask-like cue that ranks a sentence with a day, month or clock time above a bare number; it turns no word into a value, recognise reads the window",
    "frontend/js/graph-3d-places.js": "not a reader: TURNS, the names written on the stair's steps for a week (Monday to Sunday); nothing typed is read by it",
    "frontend/js/clock-panel.js": "not a reader: CLOCK_DAYS, the seven day buttons of an alarm's repeat; nothing typed is read by it",
    "frontend/js/onboarding.js": "not a reader: the week_start options (monday, saturday, sunday) of a setting, as in routes_settings",
    # 2026-11-14 (verify-d): tables the ratchet found, judged.
    # 2026-12-20 (L-chat-936): the yes/no and slot answerers' "another reader's question" cue lists.
    "src/tessellate/ai/ask_claim.py": "not a reader: `_OTHERS` is a mask that hands a comparison, a diary or a pronoun question to another reader; it turns no word into a date, window or quantity, recognise reads the window",
    "src/tessellate/ai/ask_slot.py": "not a reader: `_OTHERS` is a mask that hands a sum, a rate, a diary or a pronoun question to another reader; it turns no word into a date, window or quantity, recognise reads the window",
    "src/tessellate/ai/composer_edit.py": "not a reader: day and month names to write a heading back in the person's own order; no word becomes a value",
    "src/tessellate/ai/composer_entity.py": "not a reader: day and month names kept out of a who answer's names (a stop list)",
    # 2026-12-12 (PR 222 lanes merged): cues judged by hand, none turns a word into a value.
    "src/tessellate/ai/chat_directives.py": "not a reader: `_TARGETS` clock24 and clock12 are mask cues that spot a standing request ('use 24-hour time') and name the preference it sets; no clock time, date or quantity is read, the unit in the cue is the person's setting name",
    "src/tessellate/ai/composer_advice.py": "not a reader: `_STUDY` is a mask that tells 'what should I study before the exam' from a lookup; no word becomes a date, window or quantity, recognise reads any window",
    "src/tessellate/ai/composer_long.py": "not a reader: `_NARRATIVE` is a mask that tells a first-person day entry from a list (today and yesterday are two of its cue words); no word becomes a date or window",
    "src/tessellate/ai/persona_vary.py": "not a reader: `_SPAN` is a mask that keeps the answer's own span ('from 17 July to 4 August') whole when a lead-in is added; the span is copied, never turned into a value",
    # 2026-12-20 (L-general-1764): three files merged since the last judgement, judged by hand.
    "src/tessellate/ai/composer_note_time.py": "not a reader: `_RELATIVE_TIME` is a mask that spots a quoted note name saying today or tomorrow so a later answer does not repeat it as current; no word becomes a date, window or quantity, recognise reads the window",
    "src/tessellate/ai/persona_clock.py": "not a reader: `NIGHT`, `MORNING` and `EVENING` are masks that tell which persona lines claim a part of the day, to keep them to the hours they are true in; the hour is the person's own clock, no word becomes a date, window or quantity",
    "src/tessellate/ai/slash_extra.py": "not a reader: `INFERRED` is a mask that sends 'what happened on this day' to the existing onthisday command; the command's window is read by the command and recognise, no word becomes a value here",
    "src/tessellate/ai/composer_graph.py": "not a reader: the spelling a quoted figure's unit is labelled with on a chart axis; no value is converted, the figure is the note's own",
}

WEEKDAYS = "monday|tuesday|wednesday|thursday|friday|saturday|sunday"
DATE_RE = re.compile(
    r"(?<![a-z])(tomorrow|yesterday|tonight|day after tomorrow|"
    r"(?:next|last|this)\s*(?:week|month|year|" + WEEKDAYS + r")|"
    r"(?:week|month|year)s?\s+ago|days?\s+ago|\bago\b|in\s+\d+\s+days?|"
    + WEEKDAYS + r")(?![a-z])",
    re.I,
)
UNIT_WORDS = (
    r"km|kms|kilomet(?:er|re)s?|miles?|kg|kgs|kilograms?|lbs?|pounds?|"
    r"celsius|fahrenheit|minutes?|mins?|hours?|hrs?"
)
# Case-sensitive: HTML tag names (HR) and constants are not units.
UNIT_RE = re.compile(r"(?<![A-Za-z])(" + UNIT_WORDS + r")(?![A-Za-z])")
NUMBER_MARK = re.compile(r"\\d|\[0-9|\\s\*?[a-z]|\d")  # a digit or a digit class
REGEX_MARK = re.compile(r"\\[bdsw]|\(\?|\||\[[a-z0-9-]+\]|\^|\$")
TABLE_WORD = re.compile(r"^(" + WEEKDAYS + "|" + UNIT_WORDS + r")$", re.I)


def _norm(pattern: str) -> str:
    return pattern.replace("\\b", " ").replace("\\s", " ")


def classify_pattern(pat: str) -> str | None:
    """'date', 'unit' or None for a regex-looking string."""
    if "\n" in pat or "${" in pat or not REGEX_MARK.search(pat):
        return None
    flat = _norm(pat)
    if DATE_RE.search(flat):
        return "date"
    if UNIT_RE.search(flat) and NUMBER_MARK.search(pat):
        return "unit"
    return None


def py_scan(path: Path):
    src = path.read_text(encoding="utf-8")
    try:
        tree = ast.parse(src)
    except SyntaxError:
        return [], [], [], []
    doc_ids = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            body = node.body
            if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant):
                doc_ids.add(id(body[0].value))
    patterns, tables, keywords, mentions = [], [], [], []
    uses_re = bool(re.search(r"^\s*(import re\b|from re import)", src, re.M))
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in doc_ids:
            s = node.value
            kind = classify_pattern(s) if uses_re else None
            if kind:
                patterns.append((node.lineno, kind, s.strip()[:70]))
            elif DATE_RE.search(s) or (UNIT_RE.search(s) and re.search(r"\d", s)):
                mentions.append((node.lineno, "mention", s.strip()[:70]))
        elif isinstance(node, (ast.Dict, ast.Set, ast.List, ast.Tuple)):
            elts = node.keys if isinstance(node, ast.Dict) else node.elts
            words = [e.value for e in elts if isinstance(e, ast.Constant) and isinstance(e.value, str)]
            hits = [w for w in words if TABLE_WORD.match(w.strip())]
            if len(hits) >= 3 and len(set(h.lower() for h in hits)) >= 3:
                tables.append((node.lineno, "table", ",".join(hits[:4])))
        elif isinstance(node, ast.Compare) and any(isinstance(o, ast.In) for o in node.ops):
            left = node.left
            if isinstance(left, ast.Constant) and isinstance(left.value, str) and DATE_RE.fullmatch(left.value.strip()):
                keywords.append((node.lineno, "keyword", left.value))
    return patterns, tables, keywords, mentions


def _strip_js(src: str) -> str:
    # Blank comments, keep line structure. Strings are left: a regex literal
    # never starts inside one in this code base's style.
    src = re.sub(r"/\*.*?\*/", lambda m: re.sub(r"[^\n]", " ", m.group()), src, flags=re.S)
    out = []
    for line in src.split("\n"):
        m = re.search(r"(?<![:\"'`\\])//(?!.*[\"'`]\s*\)?;?\s*$)", line)
        out.append(line[: m.start()] if m and "://" not in line else line)
    return "\n".join(out)


#: A slash after a value and a space is a division (`w / 2 + 1 / k`), not a pattern; after `return ` it is one.
JS_REGEX = re.compile(r"(?:(?<=return )|(?<![\w)\]] ))(?<![\w)\]\"'`/<])/((?:\\.|\[(?:\\.|[^\]\n\\])*\]|[^/\n\\\[])+)/[dgimsuyv]*")
JS_NEW = re.compile(r"new RegExp\(\s*([\"'`])((?:\\.|(?!\1)[^\\\n])*)\1")
JS_STRING = re.compile(r"\"([^\"\n]*)\"|'([^'\n]*)'|`([^`\n]*)`")
JS_INCLUDES = re.compile(r"""\.(?:includes|indexOf)\(\s*["']([a-z ]+)["']""", re.I)


def js_scan(path: Path):
    src = _strip_js(path.read_text(encoding="utf-8"))
    patterns, tables, keywords, mentions = [], [], [], []
    for i, line in enumerate(src.split("\n"), 1):
        found = [m.group(1) for m in JS_REGEX.finditer(line)] + [m.group(2) for m in JS_NEW.finditer(line)]
        hit = False
        for pat in found:
            kind = classify_pattern(pat)
            if kind:
                patterns.append((i, kind, pat[:70]))
                hit = True
        if not hit:
            for m in JS_INCLUDES.finditer(line):
                if DATE_RE.fullmatch(m.group(1).strip()):
                    keywords.append((i, "keyword", m.group(1)))
                    hit = True
            if not hit:
                for lit in JS_STRING.finditer(line):
                    body = lit.group(1) or lit.group(2) or lit.group(3) or ""
                    if DATE_RE.search(body) or (UNIT_RE.search(body) and re.search(r"\d", body)):
                        mentions.append((i, "mention", line.strip()[:70]))
                        break
        words = re.findall(r"""["'](%s)["']""" % (WEEKDAYS + "|" + UNIT_WORDS), line, re.I)
        if len({w.lower() for w in words}) >= 3:
            tables.append((i, "table", ",".join(words[:4])))
    return patterns, tables, keywords, mentions


def collect():
    files = []
    for p in sorted((ROOT / "src/tessellate").rglob("*.py")):
        rel = p.relative_to(ROOT).as_posix()
        if "/vendor/" in rel or "__pycache__" in rel:
            continue
        files.append((rel, p, py_scan))
    for p in sorted((ROOT / "frontend/js").glob("*.js")):
        files.append((p.relative_to(ROOT).as_posix(), p, js_scan))
    result = {}
    for rel, p, fn in files:
        pat, tab, key, men = fn(p)
        if pat or tab or key or men:
            result[rel] = {"pattern": pat, "table": tab, "keyword": key, "mention": men}
    return result


def main(argv):
    res = collect()
    show_lines = "--lines" in argv
    groups = {"pattern": [], "table": [], "keyword": []}
    mention_only = []
    for rel, r in res.items():
        if rel in ALLOWED:
            continue
        for kind in ("pattern", "table", "keyword"):
            if r[kind]:
                groups[kind].append(rel)
                break
        else:
            mention_only.append(rel)
    ratchet = groups["pattern"] + [
        r for r in groups["keyword"] if VERDICT.get(r, "").startswith("reader")
    ]
    out = {
        "ratchet": len(ratchet),
        "ratchet_files": ratchet,
        "ratchet_pattern_files": len(groups["pattern"]),
        "pattern_files": groups["pattern"],
        "table_only_files": groups["table"],
        "keyword_only_files": groups["keyword"],
        "mention_only_files": mention_only,
        "allowed_present": sorted(a for a in ALLOWED if a in res),
    }
    if "--json" in argv:
        print(json.dumps(out, indent=1))
        return
    print(f"RATCHET (pattern + keyword readers, outside the two allowed files): {len(ratchet)}")
    print(f"READER (pattern) files outside recognise.py and timewords.py: {len(groups['pattern'])}")
    for rel in groups["pattern"]:
        print(f"  {rel}")
        for ln, kind, s in res[rel]["pattern"] if show_lines else []:
            print(f"    {ln:5d} {kind:5s} {s}")
    for label, key in (("TABLE-only readers", "table"), ("KEYWORD-only readers", "keyword")):
        print(f"{label}: {len(groups[key])}")
        for rel in groups[key]:
            print(f"  {rel}")
            for ln, kind, s in res[rel][key] if show_lines else []:
                print(f"    {ln:5d} {kind:7s} {s}")
    print("Verdicts:")
    for rel in groups["pattern"] + groups["table"] + groups["keyword"]:
        print(f"  {rel}: {VERDICT.get(rel, 'unjudged')}")
    print(f"MENTION-only files (copy, help, prompts): {len(mention_only)}")
    if "--mentions" in argv:
        for rel in mention_only:
            n = len(res[rel]["mention"])
            print(f"  {rel} ({n}), first line {res[rel]['mention'][0][0]}")
    print("ALLOWED (not counted):", ", ".join(out["allowed_present"]) or "none")


if __name__ == "__main__":
    main(sys.argv[1:])
