# Audit 1222, share 1 (a1, b1, c1): every finding read against the code

Row L-general-7353. Ids count each file's bullets in order, ideas included (the Top ten lists repeat them).
200 findings: 172 already fixed, 11 fixed here, 5 larger, 12 not a fault.

## a1

| id | verdict | evidence |
| --- | --- | --- |
| a1-1 | fixed | Markdown export marks private notes |
| a1-2 | fixed | Sort them reads the notes' own tags |
| a1-3 | larger | car/card, tax, flights fixed (b03ad69e); book list still offered a parent topic's tag: tagging.py grounds() |
| a1-4 | fixed here b03ad69e | plan/false and kin are no new tag (tagging.py _NOT_A_TAG) |
| a1-5 | fixed | link picker leaves the note itself out |
| a1-6 | fixed | phone edit reach |
| a1-7 | fixed here 93cbdd5c | Notes filter reads shouted NOT and OR |
| a1-8 | fixed | single .md download keeps tags, date, category |
| a1-9 | fixed | short note gets no whole-note title |
| a1-10 | fixed | own export is read back |
| a1-11 | fixed | number found without its comma |
| a1-12 | fixed | Most used shows plain words |
| a1-13 | not a fault | idea; the built half is a1-2 |
| a1-14 | fixed | Dr. no longer ends a sentence |
| a1-15 | fixed | no is answered no |
| a1-16 | fixed | money left figures |
| a1-17 | fixed | the note about Maya is in the answer |
| a1-18 | fixed | who-is-the needs the word held |
| a1-19 | fixed | own how-do-I answers from the note (probed: tomato blight) |
| a1-20 | fixed | not called general knowledge |
| a1-21 | fixed | when gives the event's day |
| a1-22 | fixed | run times read |
| a1-23 | fixed | what-do-I-need-to stays on the note |
| a1-24 | fixed | passive line not said as mine |
| a1-25 | fixed | flight number seen |
| a1-26 | fixed | short follow-ups not glued |
| a1-27 | larger | second half of a two-part question is dropped (goal + weekly volume answers 40 km only): composer.py part splitting |
| a1-28 | fixed | compares note with note |
| a1-29 | fixed | count is of mentions, not tags |
| a1-30 | fixed | no trailing not-found line |
| a1-31 | fixed | polite lead-in read (probed: MOT) |
| a1-32 | fixed | one date form |
| a1-33 | not a fault | idea (label lines); ask_field.py now reads labels |
| a1-34 | fixed | Ask page act card buttons |
| a1-35 | fixed | attached note limits the answer |
| a1-36 | fixed | made map is not the top source |
| a1-37 | fixed | remove tag from all |
| a1-38 | fixed | private note attach is said |
| a1-39 | fixed here d8a07085 | Needle topic and Agent line agree; 'does chat work without a model' opened with No |
| a1-40 | fixed here 9346cbb3 | a day back keeps the clock time (task_times.py) |
| a1-41 | fixed here 69d469b7 | remind-me orders are not when-I-write questions (chat_extra.py) |
| a1-42 | fixed | save-this wordings read |
| a1-43 | fixed | tab, bin, help, settings names open (probed); bare 'dark mode' is a lookup by test |
| a1-44 | not a fault | filler titles fixed; 'titled X with Y' as one title is the owner's Q5 (commands_notes.py) |
| a1-45 | fixed | polite tag wording |
| a1-46 | fixed | listed skills run when typed |
| a1-47 | fixed | bin and count questions |
| a1-48 | fixed | Guide plain questions |
| a1-49 | fixed | compress not offered with no model |
| a1-50 | fixed | Evidence points at what is there |
| a1-51 | fixed | citation mark not inside a number |
| a1-52 | not a fault | idea (attached notes as scope) |
| a1-53 | fixed | Continue after Stop continues |
| a1-54 | fixed | Stop while waking keeps the answer |
| a1-55 | fixed | waiting answer from notes |
| a1-56 | fixed | regenerate keeps a right answer |
| a1-57 | fixed | skill step not asked nine times |
| a1-58 | fixed | skill run speaks in plain words |
| a1-59 | fixed | confirm cards name notes |
| a1-60 | fixed | mode toast; a skill leaving Agent on is a written decision (skills.js) |
| a1-61 | fixed | waiting answer draws its marks |
| a1-62 | not a fault | idea (notes answer first, model upgrades) |

## b1

| id | verdict | evidence |
| --- | --- | --- |
| b1-1 | fixed | [[ pick closes the menu |
| b1-2 | fixed | palette filters on a fresh load |
| b1-3 | fixed | month and weekday queries (probed) |
| b1-4 | fixed | capture tags come from the note |
| b1-5 | fixed | move offer |
| b1-6 | fixed | one empty word files nothing |
| b1-7 | fixed | tag words (probed) |
| b1-8 | fixed | Referenced by |
| b1-9 | fixed | locked link says unlock |
| b1-10 | fixed here 79b2463e | Remind me writes plain words, three places (closes L-general-7352) |
| b1-11 | fixed | phone keeps the category word |
| b1-12 | fixed | accents folded (probed) |
| b1-13 | fixed | unknown operator said |
| b1-14 | fixed | capture focus |
| b1-15 | larger | back-to-top covers card dates, 7 of 12 scroll positions at 1440: 00-tokens-shell.css #scroll-top, needs a gutter or lift |
| b1-16 | fixed | tag leaves adapt/capture.json |
| b1-17 | fixed | explain with no model |
| b1-18 | fixed | dashboard preview is plain |
| b1-19 | fixed | unsaved edit offers save |
| b1-20 | not a fault | idea (score chip); gone |
| b1-21 | fixed | is-it-safe answered from the note |
| b1-22 | fixed | tomorrow morning |
| b1-23 | fixed | diary lines not given 'you' |
| b1-24 | fixed | to-do not reported done |
| b1-25 | fixed | relative days keep meaning |
| b1-26 | fixed | notes beat reminders |
| b1-27 | fixed | when names the date |
| b1-28 | fixed | held things found (probed) |
| b1-29 | fixed | countdown needs the event |
| b1-30 | fixed | count and unit price |
| b1-31 | fixed | whole-notebook asks |
| b1-32 | fixed | find and look up are finds (probed) |
| b1-33 | fixed | follow-up keeps its subject |
| b1-34 | fixed | him becomes the name |
| b1-35 | larger | trip question no longer answers launch gates, but the packing list is not tied to the trip: composer scope |
| b1-36 | larger | overviews are still a run of You wrote lines: composer_digest.py narration |
| b1-37 | fixed | change-over-time wording |
| b1-38 | fixed | one-note summary keeps more |
| b1-39 | fixed | yes/no and which give a verdict |
| b1-40 | fixed | no unrelated dog note |
| b1-41 | fixed | sentences end with a stop |
| b1-42 | fixed | reading list and card slips |
| b1-43 | fixed | noise line gone |
| b1-44 | not a fault | idea (short note as answer) |
| b1-45 | fixed | every weekday repeat kept |
| b1-46 | fixed | reminder time read |
| b1-47 | fixed | unbacked answer sends a count of none (chat_turn.unbacked) |
| b1-48 | fixed | long answer holds at its top (keepAtBottom.holdTop) |
| b1-49 | fixed | Guide privacy questions (probed eight) |
| b1-50 | fixed | Guide how-to leads |
| b1-51 | fixed | plain act wording |
| b1-52 | fixed | multi-thing acts |
| b1-53 | fixed | says where to do it |
| b1-54 | fixed | undo that is written in the thread |
| b1-55 | fixed | picker drops embedding models (answeringNames) |
| b1-56 | fixed | chat help matches the buttons |
| b1-57 | fixed | model's own [1] stripped (cite_marks.py) |
| b1-58 | fixed | phone foot shows a count |
| b1-59 | fixed | Remove ... Confirm or Cancel |
| b1-60 | fixed | to-do remark offers |
| b1-61 | not a fault | idea (two assistants) |
| b1-62 | fixed | keep-short rule keeps lists, says what was cut |
| b1-63 | fixed | a dead model's cut is not hidden |
| b1-64 | fixed | link related needs shared words |
| b1-65 | fixed | auto-tag uses grounded tags |
| b1-66 | fixed | web address cannot carry note words (agent_outbound.py) |
| b1-67 | fixed | allow-always excludes unasked writes |
| b1-68 | fixed | memory rules say what is not in use |
| b1-69 | fixed | read in full pages on (tools/_common.py) |
| b1-70 | fixed here 1ac2db51 | tag and pin: the second act is said as not done with no model (two_acts.points_back) |
| b1-71 | fixed | waiting claim replaced (turn_claims.py) |
| b1-72 | fixed | failed tool is crossed, not ticked |
| b1-73 | fixed | waiting lines true |
| b1-74 | fixed | embedding model refused as chat model |
| b1-75 | fixed | private-note question answered |
| b1-76 | fixed | remember that is kept |
| b1-77 | fixed | log buffer drops page files |
| b1-78 | fixed | skills list marks Needs a model |
| b1-79 | fixed | repeated call ends the turn (loop.stuck) |
| b1-80 | not a fault | idea (two tool settings) |

## c1

| id | verdict | evidence |
| --- | --- | --- |
| c1-1 | fixed | Duplicate keeps private |
| c1-2 | fixed | Expand into document refused for private |
| c1-3 | fixed | reminder keeps no private words |
| c1-4 | fixed | Continue thought stays private |
| c1-5 | fixed | export warns |
| c1-6 | fixed | bin link offers restore |
| c1-7 | fixed | colliding titles (filing_offer own_title) |
| c1-8 | fixed | titles stop at a clause (probed) |
| c1-9 | fixed | '# ' not offered |
| c1-10 | fixed | lock reloads the page (lockNow) |
| c1-11 | fixed | neighbours refreshed (linkNeighbours) |
| c1-12 | fixed | category word kept at 390 (measured) |
| c1-13 | fixed | New note hidden under the open drawer (measured at 390) |
| c1-14 | fixed | no 'matched your filters' for a word hit |
| c1-15 | fixed | Now is not listed twice |
| c1-16 | not a fault | idea (list readable copies on Make private) |
| c1-17 | fixed | code, quote and diagram notes answered |
| c1-18 | fixed | date with a year |
| c1-19 | fixed | who owns reads the Owner line |
| c1-20 | fixed | done and not done |
| c1-21 | fixed | near misses found |
| c1-22 | fixed | why keeps the reason |
| c1-23 | fixed | counts give a number |
| c1-24 | fixed | today's count is not the cap (probed: 55) |
| c1-25 | fixed | reports due Friday |
| c1-26 | fixed here 84a41893 | 'what's in my bookmarks' lists them (composer_kind_asks.py) |
| c1-27 | fixed here b5935893 | overview of my finances says no note mentions finances; park and address were fixed |
| c1-28 | fixed | budget and comparison |
| c1-29 | fixed | follow-ons keep the subject |
| c1-30 | fixed here 3051604e | that note after show me that note (reading.py) |
| c1-31 | fixed here d4eb5484 | date was right, words were 'my passport expire' (composer_carry.py) |
| c1-32 | fixed | greeting grammar |
| c1-33 | fixed | café is not a nickname |
| c1-34 | fixed | label sentences |
| c1-35 | fixed | not said twice |
| c1-36 | fixed | no raw markup |
| c1-37 | fixed | no contradicting tail |
| c1-38 | fixed | no unrelated Help pointer |
| c1-39 | fixed | make-private help says exports |
| c1-40 | fixed | listed phrasings work |
| c1-41 | not a fault | idea (matches as cards) |
| c1-42 | fixed | two reminders stay two (probed) |
| c1-43 | fixed | no '#' starter |
| c1-44 | fixed | Guide duplicate and merge |
| c1-45 | fixed | Guide answers lead with the answer (probed) |
| c1-46 | fixed | Why names its column rightly |
| c1-47 | fixed | five act phrasings (probed) |
| c1-48 | fixed | follow-up chips drop 'notes about' |
| c1-49 | fixed | delete all reminders |
| c1-50 | fixed | card drops 'Confirm below' when done (answer-kit.js) |
| c1-51 | fixed | picker offers Connect a model |
| c1-52 | not a fault | idea (thumbs-down picks the right note) |
| c1-53 | fixed | attached note gets the attached share |
| c1-54 | fixed | downloads are not agent runs |
| c1-55 | fixed | Activity tabs fit (measured 388 of 388) |
| c1-56 | fixed | MCP no-match returns no notes |
| c1-57 | fixed | 'Sent to the model' line (why.sent_say) |
| c1-58 | fixed | injection and plant notes stay Uncategorised (probed) |

## Found while reading

| id | verdict | evidence |
| --- | --- | --- |
| x-1 | fixed here 028a84ea | found while reading: a title's We or My was rewritten to You in an answer (realise.py) |
| x-2 | fixed here b95040f4 | found while reading (near c1-29): 'when is the Orion deadline' answered the Owner line (ask_field.py) |
