"""The Guide's reference, part two, middle: every feature since 0.3.0.

Moved out of `help_topics_more.py` whole (audit 1028 K24, 3,941 lines there; a
pure move, text and order unchanged). `help_topics_more.MORE_TOPICS` extends
itself with `MID_TOPICS` at the point this block used to sit, so the Guide's
order is the one it always had. Data only: its two imports
are data as well.
"""

from __future__ import annotations

from tessellate.ai.help_topics_more_mid_late import MID_LATE_TOPICS
from tessellate.core import ocr_packs, runtable

#: **Every feature since 0.3.0, large and small** (INBOX 448 (1), the owner:
#: "the help settings as well as the help info available to the agents needs
#: more expansion for all the new features both large and small so people can
#: easily find out about all the features"). The inventory is
#: `tests/test_help_coverage.py`'s `FEATURES`, read from CHANGELOG's
#: Unreleased and 0.3.x sections: before these entries 8 of its 52 rows had an
#: entry that said so, and 4 reached it from the question a person would ask.
#: Each entry was written from the controls' own labels (index.html and the
#: module that draws them) and is keyed by the words a person searches with,
#: not the feature's name ("what does the percentage mean", "where are my
#: bookmarks").
MID_TOPICS: list[dict] = []
MID_TOPICS.extend(
    [
        {
            "id": "quick-add",
            "keywords": (
                "chips under the box", "read as", "quick add", "date chip", "what it read",
                "remind me friday", "natural language date", "type a date", "wrong date",
                "time chip", "repeat chip", "tag chip",
            ),
            "body": (
                "Quick add shows what your words were read as, in chips under the box, as you type.\n"
                "## Where and what\n- It works in Reminders, Quick note, a new meeting's title, the Timeline's search and the command palette.\n"
                "- It reads a day, a time, a repeat, a person, a #tag or a span like \"last week\".\n"
                "- Enter saves what the chips say.\n- Press a chip to leave those words as words.\n"
                "## What Enter saves\n- When something needed is missing (a reminder with no time), it asks once and saves nothing until you add it, rather than guessing.\n"
                "- In Quick note a day is an offer of a reminder on the note, used when pressed or when the note starts \"remind me\".\n"
                "- On the Timeline, Enter turns a window into the From and To range and keeps the other words as the search.\n"
                "- It all works with no AI model."
            ),
            "badge": {"label": "Reminders", "tab": "reminders"},
        },
        {
            "id": "editor-offers",
            "keywords": (
                "offers under the note", "offers while i write", "remind me from a note", "date in a note to calendar",
                "sum checked", "check my sums", "wrong sum", "wrong total", "check the total", "link suggestion", "suggest a link",
                "filing suggestion", "why this category", "chips under the note",
            ),
            "body": (
                "While you write a note (Capture, or a note's Edit form), offers show as chips under the box when you pause.\n"
                "## What it offers\n- A day becomes Remind me. Press it to set the reminder, with Undo and a Show on calendar button.\n"
                "- A sum with a wrong answer, or a wrong Total: line under a column, shows the right one. Press to put it in.\n"
                "- A name another note opens with becomes a [[link]].\n"
                "- File in names the category a save would use, with its reason. A close call offers two or three.\n"
                "## Limits\n- Nothing is offered on quoted words: text in quotation marks, a code span or block, or a quote line.\n"
                "- At most five show at once.\n"
                "- It all works with no AI model."
            ),
            "badge": {"label": "Notes", "tab": "notes"},
        },
        {
            "id": "quick-note",
            "keywords": (
                "quick note", "alt+n", "jot down", "note from anywhere",
                "without leaving the page", "quick capture", "web clipper",
                "save a web page", "web page as a note", "clip a page", "paste a link",
                "clear the box", "clear what i typed", "clear button", "eraser", "undo clear", "start over on a note",
            ),
            "body": (
                "Quick note ({keys:quickNote}, or in the command palette) opens a small box over any tab.\n"
                "## Save one\n- Type and press Ctrl+Enter. The note is saved and filed in the background while you stay put.\n"
                "- Escape closes it and keeps the words for next time; Open in Capture moves them there.\n"
                "- A word you are typing is finished in grey (Tab takes it).\n"
                "- #word tags the note, [[ links a note, @ mentions a person and / opens the block menu.\n"
                "- Chips under the box show the tags, day and time it read. Press a day's chip for a reminder.\n"
                "- The reminder chip is on already when the note starts \"remind me\".\n"
                "- Private seals just that one note, in Quick note, Capture and the card's foot.\n"
                "- It starts on when Settings, Account & security says new notes start private.\n"
                "## The dashboard's Quick capture\n- It is the same take-a-note bar as the top of the Notes tab, with a title, note or to-do list, tags and colour.\n"
                "- It has Draw and pictures, keeps your words as a draft, and saves the same way.\n"
                "## Links and clearing\n- A bare link pasted into Capture or Quick note offers its page through the web clipper, while web search is allowed.\n"
                "- \"Clear\" (the eraser icon) is in every box you type into, including Ask, Chat and the popup agent.\n"
                "- In Capture it is Clear all. The title and note also have their own x.\n"
                "- It shows only while the box holds something, empties it, and Undo (in the notice, or beside the box in a popup) puts it back."
            ),
            "badge": {"label": "Notes", "tab": "notes"},
        },
        {
            "id": "note-outbox",
            "keywords": (
                "server is down", "server down", "server away", "failed to fetch",
                "waiting to save", "not saved", "lost my note", "kept on this device", "lost my edit", "unsaved changes",
                "save while offline", "saved offline", "connection lost", "try now", "board offline",
            ),
            "body": (
                "A note saved while the Tessellate server is not answering is kept on this device, and sent when it is back.\n"
                "## Notes waiting\n- This covers Capture, Save as draft, Quick note and the dashboard's Quick capture.\n"
                "- It waits at the top of the list as Waiting to save. A notice above Capture counts them, with Try again.\n"
                "- A note sent twice is still saved once.\n- A private note waits encrypted, and so does what is typed for one before it is saved. While private notes are locked, it shows as Private note.\n"
                "## Unfinished edits\n- An edit left unsaved in a note's form is kept on this device too. After a reload, Open them carries on.\n- A reminder's half-typed change is open again when you come back to Reminders.\n- Two windows with unsaved words in one document each keep their own. Opening the document offers both.\n"
                "- A private note's edit is kept sealed with the notebook instead.\n"
                "- A document's last words are kept the same way, and Put them back returns them.\n"
                "## On a board\n- Drawings, shapes, cards, new note cards, text boxes, pictures and moves made while the server is away stay put.\n"
                "- New ones are faded and are sent once it is back, while the tab is open."
            ),
            "badge": {"label": "Notes", "tab": "notes"},
        },
        {
            "id": "attachments",
            "keywords": (
                "paste a picture", "paste an image", "paste image", "paste a screenshot",
                "drag and drop", "drop a file", "attach a file", "attached file",
                "attachment card", "file card", "rename a file", "annotate", "describe with ai",
                "picture to a note", "image to a note", "file to a note",
            ),
            "body": (
                "Paste a picture into Capture or a note being edited, or drop a file on it, and it is kept with the note.\n"
                "## The file card\n- An attached file is one card everywhere: note, Capture, document, the graph and the Timeline.\n"
                "- It shows the picture or a kind icon, the name, kind, size and date.\n"
                "## Open, change or remove\n- Press the card to open it.\n"
                "- Its ... menu has Open, Download, Rename, Describe with AI, Edit description, Annotate a copy, Copy as a link, Save as a document and Remove.\n"
                "- Removing a file can be undone, and the upload is only deleted once nothing else uses it."
            ),
            "badge": {"label": "Notes", "tab": "notes"},
        },
        {
            "id": "chat-model-picker",
            "keywords": (
                "model picker", "choose a model", "pick a model", "pin a model", "pinned model", "recent models",
                "search models", "model for the chat tab", "switch the model", "which model", "composer, no model", "answer without a model",
            ),
            "body": (
                "Open the model picker from the gear under the Chat box, or the model's name in the header. In Ask and Writing it is beside the box.\n"
                "## In the list\n- It has a search, then Pinned and Recent models, then one row per source.\n"
                "- Each source row shows its count (On this computer, 4 models); press it to fold or open it.\n"
                "## Pin and choose\n- Every model has a pin that lifts it to the top.\n"
                "- The arrows move, Enter chooses (in the search, the first match) and Escape closes it.\n"
                "- “{name:withoutModel}” answers from your notes alone, for Chat and Ask, until you choose again.\n"
                "- With no server answering, the models it last had stay listed; Connect a model is under them.\n"
                "- It is the same choice as Settings, Models."
            ),
            "badge": {"label": "Chat", "tab": "chat"},
        },
        {
            "id": "chat-list",
            "keywords": (
                "search chats", "search my chats", "find a chat", "find an old chat", "old chats",
                "saved chats", "chat list", "chats list", "chat sidebar", "sort chats", "pin a chat",
                "group chats", "group my chats", "tidy my chats", "fork tree", "forks of a chat", "branch icon",
            ),
            "body": (
                "The Chats list beside the chat shows your latest saved chats, under New chat.\n"
                "## Find and open\n- The search box above it finds a chat by its title or by anything said in it and lists up to {limit:chats_found} matches.\n"
                "- A fork, or a chat with forks, wears a branch mark.\n"
                "- Press it, or Forks of this chat in the chat's ⋯ menu, for the tree of copies.\n"
                "- Each shows the turn it was forked after; press one to open it.\n"
                "- All in Library opens every chat.\n"
                "## Sort and file\n- The sort and group button sorts by Recent, Oldest, Name or Most messages.\n"
                "- It groups by day or week, or shows One list. Pinned chats stay first, and the choice is kept.\n"
                "- Each chat's menu renames, pins, archives, deletes or files it (Move to folder, New folder, Manage folders).\n"
                "- The folder-plus button makes a folder, and folders sit at the top whatever the grouping.\n"
                "- Drag one chat onto another to group both in a new folder, or onto a folder to file it.\n"
                "- A folder's menu renames or deletes it, asking if its chats stay or go, with Undo.\n"
                "## Ask for it\n- In Chat, say sort my chats by name, group my chats by week or pin the chat about Paris.\n"
                "- Or rename the chat about Paris to Trip plans, or move the chat about Paris to the folder Trips.\n"
                "- Each waits for Confirm and has Undo.\n"
                "- The agent can also list chats sorted or grouped, or run the Pin the chats I return to skill."
            ),
            "badge": {"label": "Chat", "tab": "chat"},
        },
        {
            "id": "queued-messages",
            "keywords": (
                "queue a message", "queued messages", "type while it answers", "type while it is answering",
                "send while generating", "edit a queued message", "remove a queued message",
                "cant type while it answers", "message waiting", "the box is locked",
            ),
            "body": (
                "In Chat, the popup agent and the Guide the box stays open while a reply is being written.\n"
                "## While it replies\n- Press Enter and what you typed waits in a list by the box.\n"
                "- Each goes, oldest first, when the reply before it ends.\n"
                "- Edit puts a waiting message back in the box, and the x removes it.\n"
                "## After Stop\n- Stop ends the reply and keeps the list, and nothing sends by itself.\n"
                "- Press Send to run the waiting messages in order, with what you typed last.\n"
                "- What you are typing stays in the box while the list sends."
            ),
            "badge": {"label": "Chat", "tab": "chat"},
        },
        {
            "id": "chat-attach-cards",
            "keywords": (
                "attached note", "attached a note", "attach a note to chat", "note card in chat",
                "notebook card", "attachment card in chat", "preview an attachment", "chat attachment",
            ),
            "body": (
                "What you attach from the notebook (note, document, mind map, library file, goal, reminder, contact, recording or bookmark) is one card. It has a glyph for what it is, its name, and a line: a note's age, or its next words once sent.\n"
                "## Before and after sending\n- In the box it is a small pill: glyph, name, kind in brackets and an x to remove it.\n"
                "- Hover a pill for the full name. A quoted passage or cited web page is the same pill.\n"
                "- Once sent, the cards sit above your message, on its side, and a reopened chat draws the same.\n"
                "- Press a card, or Tab to it and press Enter, for a preview.\n"
                "- The preview's Open button reads Open note, Open document, Open mind map or Open file.\n"
                "- Escape closes the preview and returns to the card.\n"
                "## Files and pictures\n- The Attach panel's Files tab lists your uploads in the Library and files attached to notes.\n"
                "- Anything you drag in from the tray is already ticked there; untick a row to take it off.\n"
                "- A picture pasted or dropped into the box stays private to that chat; the model still sees it.\n"
                "- It is not in the Library, searched or read for text. Add to library files it, with Undo.\n"
                "- Pictures pasted into a document are private the same way.\n"
                "- In Settings, Filing and pictures, File pictures pasted into documents and chats in the Library files them."
            ),
            "badge": {"label": "Chat", "tab": "chat"},
        },
        {
            "id": "filing",
            "keywords": (
                "percentage", "percent", "how sure", "confidence", "check this", "filed", "filed without ai",
                "stuck on filing", "still filing", "file by meaning", "file it myself",
                "wrong category", "uncategorised", "uncategorized", "choose category",
                "filing style", "review queue", "is:review", "accept the filing",
                "what is filing", "how does filing work", "how filing works",
                "why was it filed", "why this category", "new category", "sensitive notes",
                "file health notes", "health notes", "money notes",
            ),
            "body": (
                "Each new note is filed into a category in the background.\n"
                "## What the card shows\n- A filing Atlas is sure of says nothing more. One it is not sure of shows Check this beside the category.\n"
        "- Press it for the reason, File in the next best, Keep in the one it chose, or Choose another category.\n"
        "- The next best is also a button beside it, and every answer can be undone.\n"
        "- How sure it was, as a percentage, is in the category's own menu and in History, which names the model.\n"
        "- That is Atlas's estimate, not the model's raw number. It is lowered when your other notes disagree or the category holds few notes.\n"
        "- A word-filed note is read again when edited, and asks instead of moving if the words now disagree.\n"
        "- A note you filed yourself is never asked about.\n"
                "## Without a model\n- With no AI model, your notebook's words and built-in topics file it, only into categories you have.\n"
                "- It needs a telling word, never an everyday one like ask or booked, and says why.\n"
                "- For example: It mentions squat (Fitness), like the 9 notes in Gym.\n"
                "- Unsure, it stays in Uncategorised as Needs a category, with File in and New buttons, first in the editor's category menu too. New only acts when pressed.\n"
                "- Presents, shopping lists and notes about a person file into Gifts, Shopping or People.\n"
                "## While it files\n- A note showing Filing offers File by meaning now, Leave it where it is and File it myself.\n"
                "- Stop in Settings, Background tasks files every waiting note by meaning.\n"
                "- A note you file yourself is never moved by a late answer. Moving notes by hand teaches it.\n"
                "- More switches: Filing settings."
            ),
            "badge": {"label": "Notes", "tab": "notes"},
        },
        {
            "id": "filing-settings",
            "keywords": (
                "ask when unsure", "ask me when filing is not sure", "filing options",
                "filing options menu", "unsure filing", "wait for me to choose",
                "load the search model", "search model at launch", "filing style",
                "filing settings",
            ),
            "body": (
                "Filing's switches, in Settings, Filing and pictures.\n"
                "## Choosing yourself\n- There is no switch that turns filing off. You can choose a note's category yourself in the Filing box on the Capture tab.\n"
                "- File two by hand into one category and the saved line offers that as a rule. Stop is under the switch.\n"
                "- Filings Atlas was unsure of wait in is:review, with Accept the filing on the note's menu.\n"
                "## When unsure\n- Ask me when filing is not sure is off by default, also in Capture's Filing options menu.\n"
                "- It holds any filing under 70%: the note waits in Uncategorised and offers two or three choices.\n"
                "- A note about health, money, family, law or identity is offered as a choice instead, unless the next switch is on.\n"
                "- In Settings, Filing and pictures: “File health, money and family notes by their words too” files them.\n"
                "## Search model and style\n- Load the search model when the app starts readies filing by meaning at launch, else on the first note.\n"
                "- Off, the first note waits a few seconds.\n"
                "- Let the search model go after an idle hour frees its memory. The next search loads it again.\n"
                "- Filing style files by topic, by project or by time."
            ),
            "badge": {"label": "Filing and pictures", "section": "filing"},
        },
        {
            "id": "suggested-tags",
            "keywords": (
                "suggested tag", "suggested tags", "plus tag", "plus tags", "+ tag",
                "tag suggestion", "stop suggesting", "don't suggest tags", "dont suggest tags", "add tag chip", "dismiss a tag", "tag with atlas",
                "why is this tag suggested", "why this tag", "turned down", "offer again",
                "suggested title", "suggested link", "filing suggestions", "related notes at filing",
            ),
            "body": (
                "Tags Atlas suggested stay on the note's card as a chip of two halves.\n"
                "## Take or turn down\n- \"+ tag\" adds it. The x half (Dismiss) stops suggesting it, and the notice has Undo.\n"
                "- The Edit form lists those turned down under Not suggested.\n"
                "- A note with fewer than three tags shows a quiet \"+ Tag\". It opens up to three suggestions and a field.\n"
                "- Its ... menu has \"Don't suggest tags for this note\". \"Suggest tags for this note again\" turns them back on.\n"
                "- A tag turned down on three notes is offered less everywhere. Manage tags lists it under Turned down, with Offer again.\n"
                "## Where they come from\n- With no AI they come from your own tags, in the note or on similar and linked notes.\n"
                "- With room left, a subject you have not tagged, named two ways (gym and squats make #fitness).\n"
                "- Or a word the note says twice that few of your notes say, such as golf.\n"
                "- Words in quotation marks and a scan's footer do not count.\n"
                "- A tag is offered only when the note has a word for it, at most three. Point at one for the word.\n"
                "- Tag and file with Atlas and Capture, while you type, suggest the same way.\n"
                "## Titles and links\n- A \"+ Title\" chip writes a title on the first line: its first sentence, or the model's.\n"
                "- A \"Link\" chip links up to three similar notes, with the kind the note's words say (follow-up makes Continues).\n"
                "- Point at one for the words they share.\n"
                "- The x half dismisses it for good."
            ),
            "badge": {"label": "Notes", "tab": "notes"},
        },
        {
            "id": "tag-manager",
            "keywords": (
                "manage tags", "tag manager", "rename a tag", "rename tag", "merge tags",
                "merge a tag", "remove a tag", "delete a tag", "every tag", "tag counts",
                "tags row", "tag chip", "right click a tag", "right-click a tag",
                "tags everywhere", "duplicate tags", "similar tags", "sort tags",
                "unused tags", "used once",
            ),
            "body": (
                "The tag manager lists every tag with how many things carry it, notes and the rest.\n"
                "## Open it\n- Use the Notes ... menu (Manage tags), Manage tags under the sidebar's Tags row, Settings or the command palette.\n"
                "## Rename, merge, remove\n- Remove a tag from all notes, rename it or merge it into another, one or several at a time.\n"
                "- Documents, files, recordings and saved links follow, each change shows in the notes' history, and one Undo reverses it.\n"
                "- Tags nested under it follow too: uni/bio with uni. Renaming onto a tag that exists merges the two. Merge into folds one or more into another.\n"
                "- Select several with Space to merge or remove them together. Nothing tagged is ever deleted.\n"
                "## Sort and tidy\n- Sort by name, notes or most recent. Used once lists tags on one thing, the usual place for a typo.\n"
                "- Look-alikes (idea and ideas, to-do and todo) are offered as one Merge above the list.\n"
                "- The count after a tag shows what has it.\n"
                "- Tags turned down on three notes or more are under Turned down, where Offer again restores one.\n"
                "## One note or many\n- Right-click a tag chip (or menu key): Show notes, Rename in all notes, Remove from this note, Manage tags.\n"
                "- Hover a tag chip on a note card to see how many notes carry it.\n"
                "- The selection bar's Tags adds or removes tags on every selected note at once.\n"
                "## Keys\n- Arrows move, Space selects, Enter shows what has it, F2 renames and Delete removes."
            ),
            "badge": {"label": "Notes", "tab": "notes"},
        },
        {
            "id": "tidy",
            "keywords": (
                "tidy", "tidy up", "clean up", "cleanup", "clean up notes", "broom",
                "weak links", "link reasons", "similar in meaning", "specific reason",
                "why are these linked", "auto tags", "tags atlas added", "low confidence",
                "tags used once", "look alike tags", "near duplicate", "duplicate notes",
                "find duplicates", "uncategorised", "short notes", "empty notes",
                "old reminders", "stale reminders", "without the ai", "without ai",
                "sort into categories", "sort my notes", "organise my notes", "organize my notes", "no category",
                "bulk", "housekeeping", "apply automatically",
                "categories that overlap", "category names", "similar categories",
                "patterns", "confirm a pattern", "not right", "wrong pattern", "insight",
                "dismiss a suggestion", "delete a suggestion", "hide a suggestion",
            ),
            "body": (
                "Tidy is the broom in the Notes dock, beside the search help. Its number is how many things reviews found.\n"
                "## Run a review\n- The overview lists all eleven reviews, each a rule with no AI, with a count. Clear ones fold into one line that opens them.\n"
                "- Press a row to open one, and back to return.\n"
                "- Tick rows (each says why and what the button does), then press it. One Undo puts the batch back.\n"
                "- A notice, {keys:undo} or Recent runs undo it.\n"
                "- A row's cross dismisses it for good (Undo restores it).\n"
                "- Apply automatically runs a review after each note is filed.\n"
                "- Merging, renaming, binning and removing once-used tags never run on their own.\n"
                "## The reviews\n- Links to explain (Add reasons) says what two notes share. Also Weak automatic links (Remove links) and Tags Atlas added that fit poorly (Remove tags).\n"
                "- Tags used once (Remove tags), Tags that look alike (Merge tags) and Near-duplicate notes (Merge notes).\n"
                "- Notes without a category (Move notes, or Sort into categories, also in the command palette).\n"
                "- Categories that overlap, Category names (Rename), Empty or very short notes (Move to bin) and Reminders long past.\n"
                "- Each review's description says what its button will change.\n"
                "- Links to explain can Add reasons to all in the background, stoppable in Settings, Background tasks.\n"
                "- Below, Patterns lists what the notes measure, each with Confirm and Not right."
            ),
            "badge": {"label": "Notes", "tab": "notes"},
        },
        {
            "id": "note-groups",
            "keywords": (
                "group notes", "groups", "note group", "note groups", "gather notes",
                "collect notes", "put notes together", "group notes together",
                "also file under", "more than one category", "two categories",
                "multiple categories", "note in two categories", "second category",
            ),
            "body": (
                "A group is a set of notes you gather by hand, apart from categories and tags: nothing files into it and no sorting moves a note out of it.\n"
                "## Use a group\n- Press a note's category chip and choose Add to a group, or make a new one.\n"
                "- The sidebar's Groups row lists them. A group's menu shows, renames or deletes it, keeping the notes.\n"
                "- In the Notes box, group:\"Trip plans\" shows one group's notes.\n"
                "## More than one category\n- A note keeps its filed category and can sit in others: the chip menu's Also file under.\n"
                "- Filing by meaning adds one more itself only when two categories fit almost equally; take it off and it stays off.\n"
                "- It then shows under each one in the sidebar and in a category filter, search, Ask and exports."
            ),
            "badge": {"label": "Notes", "tab": "notes"},
        },
        {
            "id": "manage-categories",
            "keywords": (
                "manage categories", "merge categories", "merge two categories",
                "split a category", "delete a category", "category colour",
                "category color", "colour of a category", "color of a category",
                "rename a category", "notes in a category", "view category",
                "category chip", "duplicate categories", "similar categories",
                "empty categories", "sort categories", "colour several categories",
                "category icon", "category emoji", "icon for a category", "automatic category icons",
            ),
            "body": (
                "Manage categories makes, renames, merges, splits and deletes categories.\n"
                "## Open it\n- It is on the Categories head in the notes sidebar, a category's ... menu, Settings and the command palette.\n"
                "## Change a category\n- Make one with New category. Every change can be undone.\n"
                "- To rename a category, choose Rename in its three-dot menu.\n"
                "- To delete a category, choose Delete there; it asks where its notes go.\n"
                "- Deleting can always keep the notes in Uncategorised. Nothing you write is deleted here.\n"
                "- Merge one with a category's menu, Merge into, or select several with Space or Select all.\n"
                "- Split moves some notes into a new one. Pick them, or review groups suggested by tags or by Atlas.\n"
                "## Colour and icon\n- Colour and icon is in a category's menu, the menu of the badge on a note, and New category.\n"
        "- It gives one of twelve swatches, or Automatic, and a mark, shown wherever the category is named.\n"
        "- An icon is chosen from its name and notes when one fits. Pick another, Choose and Use colour dot change it.\n"
        "- Your own choice is never replaced. Several can be coloured, merged or deleted at once.\n"
        "- To turn automatic icons off, use Settings, Filing and pictures, Automatic category icons.\n"
                "## Sort and suggestions\n- Sort by name, notes or recent use. Empty lists those with no notes, and counts open the notes.\n"
                "- Tidy suggestions merge alike names and remove categories empty for thirty days. Not these stops asking.\n"
                "## Move notes\n- A note's category chip has Show notes in the category, Move to another category and Manage categories.\n"
                "- Drag a note's category label onto another category, or tick notes and choose Move to.\n"
                "- Moving a note Atlas filed teaches it (Learned: X goes to Y); Undo takes it back.\n"
                "## Keys\n- Arrows move, Space selects, Enter shows the notes, F2 renames and Delete deletes."
            ),
            "badge": {"label": "Notes", "tab": "notes"},
        },
        {
            "id": "note-history",
            "keywords": (
                "note history", "who changed", "who edited", "changed my note",
                "edited by atlas", "you and atlas", "two windows", "two tabs",
                "edited twice", "conflict", "keep your version",
                "then and now", "what did it say", "time travel", "as of",
            ),
            "body": (
                "A note's History (in its menu) lists every change and who made it.\n"
                "## Who changed it\n- It says You, Atlas, or You and Atlas (a save that took an Improve writing suggestion), with time on hover.\n"
                "- It also says who filed the note and how sure, and names the model for AI changes.\n"
                "## Go back or compare\n- Put back any earlier version. Then and now compares it with today's note, sentence by sentence.\n"
                "- It marks Changed, Contradicts then, No longer says or Says now. With a model on, it judges each pair.\n"
                "- In Ask, the clock button answers from your notes on a day you pick, by date or slider.\n"
                "- Back to now returns to today. Notes are grouped by the month each version was written.\n"
                "## Two windows\n- In two windows, a save over text changed elsewhere is refused. Choose Keep mine, Take theirs or Compare.\n- A document you overwrite keeps theirs in History.\n- Undo after Keep mine puts theirs back in a note or file."
            ),
            "badge": {"label": "Notes", "tab": "notes"},
        },
        {
            "id": "notes-list",
            "keywords": (
                "sort notes", "recently edited", "a to z", "copy link", "copy wiki link", "copy app link",
                "connections column", "beside the list", "forgotten", "close to this",
                "backlinks", "unlinked mentions", "mentioned, not linked", "linked mentions", "referenced by", "what points at this",
                "most used", "note order", "open beside", "side by side", "two notes at once", "f2", "edit a note", "edit note", "change a note", "open a note", "write in a note",
            ),
            "body": (
                "Sort, edit and follow the notes in your list.\n"
                "## Sort and open\n- Sort by Newest first, Oldest first, Recently edited, A to Z, Most used or Forgotten first. It is remembered.\n"
                "- A note's menu has Copy wiki link (into another note), Copy app link (opens it in the app) and Open beside.\n- Open beside, in a document's menu too, reads it in a panel beside the page you are on.\n"
                "- On a focused note, F2 edits it, Delete deletes it, and Home and End jump to the ends of the list.\n"
                "## Edit a note\n- Press the pencil on its row (F2; phones: menu, Edit), change it in place, then Save.\n"
                "- One box holds the title, properties and text. The category chip has a menu, and tags are chips.\n"
                "- Add tag takes Enter or a comma, and pressing a tag removes it. Formatting icons sit above, the rest behind More.\n"
                "- Related notes fold into one \"suggested links\" line.\n"
                "- The foot has Attach a link (a saved bookmark), the word count, Cancel and Save.\n"
                "- In the text, {keys:find} finds and Ctrl+H replaces.\n"
                "## Connections column\n- In windows 1280 wide or more, the note you are reading has a Connections column beside the list.\n"
                "- Link there turns those words into a [[link]]. Similar, not linked holds notes about the same things, with what the two share and a Link each.\n"
                "- Also about, then a name, lists other notes that name that person. On a phone these stand under the open note; Back returns to it.\n"
                "- Referenced by, in the menu of a note, goal, reminder or recording, lists what points at it. A link to its address counts.\n"
                "- Drag its left edge to change its width, or use arrow keys on it. Home puts it back; this device keeps the width."
            ),
            "badge": {"label": "Notes", "tab": "notes"},
        },
        {
            "id": "card-content",
            "keywords": (
                "table in a note", "code block in a note", "remote image",
                "picture from the web", "image not loaded", "note card",
                "what a card shows", "create a linked note", "link mode", "headings", "outline of a note", "jump to a heading",
                "notes as cards", "notes gallery", "masonry", "notes views", "gallery view", "card columns", "gallery", "cards view", "columns of notes",
            ),
            "body": (
                "What a note card shows.\n"
                "## Views\n- Notes has three views: Rows, Cards (one column of whole notes, the default) and Gallery.\n"
                "- Gallery: as many columns as fit (one on a phone), newest at the top left.\n"
                "- A reply thread stays in its parent's column, and arrow keys move across and down.\n"
                "## What is drawn\n- Tables and code blocks look as in a document, with Copy, and named languages are coloured.\n"
                "- Search does not mark words inside them. Rows shows each as one short line and a first picture as a small square.\n"
                "- A web picture is not loaded, because the notebook works offline. The card links to it instead.\n"
                "## Links and buttons\n- A [[link]] to a note that does not exist has a Create chip beside it, which offers to make the note or a document of that name.\n"
                "- Esc leaves link mode (Link to another) and takes its notice down.\n"
                "- A note with three or more headings has a Headings row in its ... menu: pick one and the card opens out and scrolls to it.\n"
                "- A card's buttons take its time's place on the last line, so text keeps the full width."
            ),
            "badge": {"label": "Notes", "tab": "notes"},
        },
        {
            "id": "addresses",
            "keywords": (
                "address", "url", "address bar", "web address", "browser back",
                "back button", "deep link", "link to this view", "own address",
                "copy app link", "app link", "link to a note", "hyperlink", "share a note",
            ),
            "body": (
                "Every view has its own address, such as #/notes/12, #/chat/45, #/docs/7, #/library/images or #/settings/appearance.\n"
                "## Use an address\n- A reload keeps the view, and a bookmark or pasted link opens it.\n"
                "- The browser's Back and Forward walk the app's history, and the window title names the view and what is open.\n"
                "## Copy a link\n- Choose Copy app link in a note, document, board, mind map or chat menu. The address opens it while the app runs.\n"
                "- Paste it into a note or a document and it becomes a link that opens in the same window.\n"
                "- Copy wiki link is the other one: a [[link]] for pointing at a note or document from inside a note."
            ),
            "badge": {"label": "Notes", "tab": "notes"},
        },
        {
            "id": "bookmarks",
            "keywords": (
                "bookmark", "bookmarks", "reading list", "saved links", "saved link",
                "read later", "by site", "web links", "my links", "mark read",
                "bookmark link", "link folder", "bookmark folder", "duplicate bookmarks", "cards view", "link card", "get preview",
            ),
            "body": (
                "Library, Bookmarks is a reading list of web links; Add bookmark saves one.\n"
                "## Read and view\n- Unread and Pinned narrow the list, with counts. Opening a link marks it read, and Read later undoes that.\n"
                "- Sort by newest, oldest, title or By site (folds per site), and view a List or Cards.\n"
                "- A link's page is beside the list in a wide window, else tapping its title opens it: Open, Read here with find, Edit and what names it.\n- Under a short list are addresses in your notes to Add, or Not now.\n"
                "- With web on (Settings, Web search), saving fetches icon, excerpt and text, as does Refresh. Off, nothing is requested.\n- A web link on its own line is a card. Get preview, beside it, asks that site once for its title and picture.\n- Both are kept here. A link in a private note asks you first, and the card's right-click menu has Remove preview.\n"
                "## Folders and icons\n- Icon and colour, in a link's or a folder's menu, picks an emoji and highlight colour, any colour included.\n"
                "- Drag a link onto a folder chip, another link (filed together) or All (taken out). New folder makes one.\n"
                "- Drag a folder onto another to nest it, one level; double-click or F2 renames it. Right-click or hold one for the rest: Manage, Delete.\n"
                "## Manage many\n- Duplicates appears when one address is saved twice (www, slash or tracking marks ignored). Keep one of each removes extras.\n"
                "- Pin is in a link's menu. Several selected offer Move to folder, Mark read and Pin.\n"
                "- Pinned links lead every order but By site, and every delete has Undo.\n"
                "## Import and tags\n- In a note or document, the / menu's Bookmark link inserts one.\n"
                "- The ... menu's Import bookmarks file adds a browser export, skipping saved ones, with Undo.\n"
                "- Export bookmarks saves a file a browser can import.\n"
                "- Links can carry tags (commas, in Add or Edit). Each chip filters across folders, and search finds them."
            ),
            "badge": {"label": "Library", "tab": "library"},
        },
        {
            "id": "contents",
            "keywords": (
                "contents", "table of contents", "outline of my notebook",
                "whole notebook", "notebook outline", "tree of notes", "index of notes",
                "expand all", "collapse all", "group by", "group the index",
            ),
            "body": (
                "Library, Contents is the whole notebook as a tree.\n"
                "## Group it\n- Group by category, tag, topic, month, folder or type (By category, By tag and so on). Groups fold at headings.\n"
                "- A document lists its headings, so a press jumps straight to one.\n"
                "- A long group shows its first few rows; 7 more opens the rest in place, and the rail beside it jumps to a group.\n- Expand all and Collapse all, in the ⋯ menu, open or fold every group.\n"
                "- By month puts each document under the month it was made, with that month's notes.\n"
                "- By topic uses subjects the graph finds in links. F2 or right-click a heading to rename it or show it on the graph.\n"
                "- By type groups notes under their note type (Meeting, Book, your own), and the notes with no type come last.\n"
                "## Keys\n- Up and Down move, Right opens a row, Left folds it, Home and End jump and Enter opens.\n"
                "- A note written here has no folder. Folders come from an import."
            ),
            "badge": {"label": "Library", "tab": "library"},
        },
        {
            "id": "answer-pictures",
            "keywords": (
                "pictures in answers", "images in answers", "image in chat",
                "picture in chat", "sketch in chat", "show the picture",
                "thumbnail", "photo in the answer", "picture in note", "[picture 1]",
                "figure in the answer", "show me the sketch",
            ),
            "body": (
                "An answer drawing on a note with pictures or sketches shows up to three small ones.\n"
                "## Where they show\n- They sit beside the note's numbered chip under Cites; +n means more.\n"
                "- The chip opens the note; a picture opens in the image viewer, with its caption and the text read off it.\n"
                "## In the answer itself\n- Atlas can place a picture in its answer with [picture 2], or [picture 2.2] for a second.\n"
                "- It shows as a figure with its caption and a From note 2 link; click for the image viewer.\n"
                "- Atlas shows one only when it answers or shows the point.\n"
                "- Ask for it (show me the sketch) and a cited note's picture appears anyway.\n"
                "- At most three figures an answer; reopening the chat draws them again."
            ),
            "badge": {"label": "Chat", "tab": "chat"},
        },
        {
            #: INBOX 1300 C30: the viewer's two bars, filmstrip, keys and gestures.
            "id": "image-viewer",
            "keywords": (
                "image viewer", "lightbox", "view a picture", "zoom a picture",
                "rotate a picture", "actual size", "filmstrip", "next picture",
                "pinch to zoom", "swipe pictures", "download a picture",
                "open in a new tab", "picture details", "copy an image", "copy image",
                "copy a picture", "save a picture",
                "play a video", "where is this picture used",
            ),
            "body": (
                "A picture or file opens in the viewer.\n"
                "## Around the viewer\n- The bar names it and your place (2 of 5), with Download, Details, the ⋯ and Close.\n"
                "- Details opens a panel: size, added date, where used, your mark, caption and text read off it.\n"
                "- The ⋯ copies the picture or text, exports text, opens a new tab, reads it with AI, renames or deletes.\n"
                "- With more than one file a filmstrip beside it jumps to any of them.\n"
                "- A video or a sound file plays here.\n"
                "## Zoom and pages\n- The foot zooms out, in, fit, 1:1 and Rotate. Type a percentage (150, Enter) or pick 25 to 400 and Fit.\n"
                "- A PDF's “Page 3 of 12” is a field too: type 7 and Enter, or open its arrow for pages.\n"
                "- On a trackpad, pinch to zoom.\n"
                "- Scroll zooms at the pointer, drag moves, and double-click switches fit and actual size.\n"
                "- Keys: Left and Right, plus and minus, 0, 1, R, I, Ctrl+C (copy the picture), Escape.\n"
                "- On a phone, swipe and pinch.\n"
                "## Copy and see text\n- Right-click a picture anywhere (hold on a phone) for See text on the page, Copy image and Save image.\n"
                "- It works here, in the Library, in the chat, in a note or on a staged file.\n"
                "- If the browser will not copy a picture, its link is copied.\n"
                "- The bars fade while the mouse rests and return on movement, except with keyboard or reduced motion."
            ),
            "badge": {"label": "Library", "tab": "library"},
        },
        {
            #: INBOX 688, 714: the Ask box's AI switch (K34).
            "id": "answers-from-notes",
            "keywords": (
                "from your notes", "answer without ai", "no ai answer", "answer with no model",
                "composed answer", "without the ai", "ai or notes", "notes instead of ai",
                "switch off the ai", "ai off", "who answers", "ask without a model", "use ai",
                "save answer as document", "answer as mind map", "keep the answer",
            ),
            "body": (
                "Ask on the Notes tab has an AI switch beside its answer-length picker.\n"
                "## Model or no model\n- On, your model writes the answer, marked Atlas and the model's name.\n"
                "- Off, it is marked Composer, from your notes, with no AI.\n"
                "- With no model running, the Chat tab answers the same way and its box stays open.\n"
                "- Agent mode is then greyed without “{name:pkgTools}” (the app's own tools go first).\n"
                "## What the answer says\n- It opens with the answer. A topic opens with how many notes and which months.\n"
                "- For example: You have eleven notes about uni, from one semester, July to early November.\n"
                "- Three or more dated notes read as a few short paragraphs, related notes in one sentence.\n"
                "- It ends with one insight. It quotes your slang and cheers a finish.\n"
                "- One source mark lights its note.\n"
                "- It says what your notes lack (Nothing yet on due dates) or how stale a fact is (Nothing on bench since September).\n"
                "- It can end with one offer you press (a reminder, checklist or note, with Undo).\n"
                "## Counts and lists\n- A count leads with its figure; a person is a card, a comparison a table.\n"
                "- What is left is a checklist; a list past five lines gets Show more.\n"
                "## Follow on and keep\n- Next week is said as the day it meant.\n"
                "- The ... by Copy keeps the answer as a note, a document or a mind map.\n"
                "- Asked what it can do (can you search the web?), it says whether and how; it never searches.\n"
                "- Tell me more, or the second one, follows on from the answer before.\n"
                "- Every sentence cites a note. The app says which of your words no note held.\n"
                "## The No model connected line\n- The No model connected line sits above the Chat box and the Ask box; its close button hides it.\n"
                "- It returns at the next start of the app.\n"
                "- Connecting a model in Settings, Models always brings the answers back.\n"
                "- Hide the line for good under {name:modelServer}."
            ),
            "badge": {"label": "Notes", "tab": "notes"},
        },
        {
            #: L737 (owner, 2026-11-12): who answers plain Ask, as a Settings choice.
            "id": "ask-answerer",
            "keywords": (
                "who answers ask", "who answers plain ask", "ask answered by", "ask use my model", "ask from my notes by default",
                "default answerer", "notes answerer", "ask without the model", "small model ask",
            ),
            "body": (
                "Settings, Models, Who answers plain Ask picks Your model (the default) or Quoted from your notes.\n"
                "## Who writes it\n- With your model, Ask writes the answer and cites your notes.\n"
                "- With Quoted from your notes, the app answers a plain question by quoting your notes, with no AI.\n"
                "- A small model (3B and under) answers best this way.\n"
                "## Long messages\n- A long message is read for its questions, and a quoted title is matched whole.\n"
                "- Several questions are answered in order; an entry with no question is offered as a note.\n"
                "- It is the same switch as the one beside the answer length in Ask; this computer keeps its own choice.\n"
                "- With no model running the answer is always from your notes."
            ),
            "badge": {"label": "Models", "section": "models", "target": "ask-answerer-row"},
        },
        {
            "id": "follow-up-trail",
            "keywords": (
                "follow-up", "follow up", "followup", "suggested question",
                "ask next", "next question", "breadcrumb", "bread crumb",
                "trail", "where did this question come from", "question chain",
                "tell me more", "what about", "the second one", "two meanings", "open chip",
            ),
            "body": (
                "Under a finished answer, Chat and Ask both offer Next questions.\n"
                "## The Follow-up of line\n- A question sent from Next questions shows a Follow-up of line with each earlier question as a link.\n"
                "- In Chat a link scrolls to that question and lights it.\n"
                "- In Ask it opens the earlier answer under the line; a second press folds it.\n"
                "- The line is saved with the chat. A question you type yourself starts a new chain.\n"
                "## Short follow-ups\n- “what about running?”, “and Oppenheimer?” or “the second one” is answered like any question.\n"
                "- “no, the data structures one” holds for the next follow-up.\n"
                "- tell me more, once all is said, says your notes hold no more.\n"
                "- After a trip, when do we leave?, how long is it? and how much will it cost? ask that trip's note.\n"
                "- who owns it?, the to-do list?, the second one and where did you get that? work the same way.\n"
                "- Remind me to call him keeps the name of the person you were asking about.\n"
                "- A word meaning two things (python the code or snake) takes the newer and offers the other.\n"
                "## Chips\n- A question the answer suggests (ask me \"...\", Try \"...\") joins them.\n"
                "- Its quoted words in the answer are a button that asks it too.\n"
                "- After a hello or what can you do?, chips ask about your most used categories and tags.\n"
                "- A chip reading Open “title” opens that note or document at once, model or not, as typing it does.\n"
                "- With a note open, a hello, what is next or an answer from it offers to pick it up.\n"
                "- Its chips are Open it, Go through it and Not now; yes means Go through it.\n"
                "- It walks the open checklist items one at a time, with Done, Skip and Edit, and Undo."
            ),
            "badge": {"label": "Chat", "tab": "chat"},
        },
        {
            "id": "why-this-answer",
            "keywords": (
                "why this answer", "why trail", "how was this answered", "how did you get that",
                "where did this answer come from", "which model answered", "evidence", "how it was made",
                "how long did it take", "what did it search", "explain the answer",
                "transparent", "process lines", "chips under the answer", "answer foot",
            ),
            "body": (
                "Under an answer in Ask, Chat and the popup agent is one row of two text buttons with arrows.\n"
                "## The two buttons\n- One is the sources (Sources, or Also read); the other is How it was made.\n"
                "- How it was made holds this trail and patterns to check.\n- Elsewhere in your notebook, under the answer: up to three linked notes, each with why.\n"
                "- The filled chips after Next: are questions to ask.\n"
                "- In Chat and the popup agent the row ends with the time; Copy and other actions sit at the end.\n"
                "- Each opens its part below, one at a time.\n"
                "## Why this answer\n- Why this answer, inside How it was made, lists the steps, each with seconds since you asked.\n"
                "- It shows how the question was read, what was searched, how many notes matched and what was sent.\n"
                "- It names the writer: Atlas from your notes with no model, or the model.\n"
                "- It says if the model was handed the app's own answer as a fact.\n"
                "- It also gives the shape, how many of the matching notes it cites, and the time taken.\n"
                "## The cards\n- A Matching records card shows title, two lines (Show more), category, date, match percentage and reason.\n"
                "- N links opens the notes it links to.\n"
                "- A story of several threads has a chip per thread; press for only its notes (3 of 9), again for all.\n"
                "- The answer itself does not change.\n"
                "- Under an answer, a card shows each note and document it names.\n"
                "- Around this note on a card opens linked and similar notes under it; press again to close.\n"
                "- Once you have opened a thread or neighbours, a trail (Answer, thread, note) shows where you are.\n"
                "- Its arrow, a step on it or the browser's Back goes back one step."
            ),
            "badge": {"label": "Notes", "tab": "notes"},
        },
        {
            "id": "line-verdicts",
            "keywords": (
                "wrong fact", "pin as true", "pinned", "this is wrong", "that's not right",
                "mark a line wrong", "the answer is wrong", "stop saying", "correct an answer",
                "is this line right", "confirm a line",
            ),
            "body": (
                "Press a numbered mark in an answer, or a sentence to light its source.\n"
                "- Under the note's words, Is this line right? has Confirm and Not right.\n"
                "## What each does\n- Not right leaves those sentences out of every later answer and out of what filing reads.\n"
                "- No pattern that quotes them is offered.\n"
                "- Confirm pins them as true, said as your word with the day you pinned them.\n"
                "- A model reads them that way too.\n## Undo and keep\n- Each goes on the undo stack.\n"
                "- Settings, What it knows about you lists Marked wrong or Pinned as true; Delete takes it back.\n"
                "- The note itself is never changed."
            ),
            "badge": {"label": "Notes", "tab": "notes"},
        },
        {
            #: Audit 1028 E59, E60, E62: the three per-answer ways to say "not that".
            "id": "answer-menu",
            "keywords": (
                "regenerate", "regenerate as", "retry an answer", "answer again", "another persona",
                "wrong answer", "this answer is wrong", "mark an answer wrong", "thumbs down", "read more notes", "edit your question", "keep the earlier version", "edit and resend",
            ),
            "body": (
                "An answer's menu (the three dots under it) has three ways to ask for a better one.\n"
                "## Ask again\n- Regenerate from here asks again, reading more notes each time (5, 10, 15, up to 20).\n"
                "- A retry ignores a category the question named, so a missed note can come in.\n"
                "- Regenerate as answers as one of your personas, this once; the persona picker stays.\n"
                "- Regenerate with answers once with the same model, another installed one, or from your notes alone.\n"
                "- Each regenerate or edit keeps the earlier answer; a 1 of 2 pager steps between versions.\n"
                "## Wrong or edited\n- This answer is wrong puts its cited notes last for such a question; twice leaves them out.\n"
                "- It shows only where the answer cites a note, never in a private chat, with Undo.\n"
                "- Editing your question clears the replies after it.\n"
                "- In a saved chat, Keep the earlier version as a copy (on by default) saves \"before the edit\".\n"
                "## Keep or rate\n- In Ask the menu keeps the answer as a note, document, mind map or flashcards, with Undo.\n" "- Print this answer opens the print dialog, to print it or save it as a PDF.\n"
                "- It can set a reminder to come back, or rate it good or not good.\n"
                "- Ratings stay in your data folder, never sent anywhere.\n"
                "- On a phone a Chat answer shows only Copy and the dots."
            ),
            "badge": {"label": "Chat", "tab": "chat"},
        },
        {
            "id": "library-skills",
            "keywords": (
                "ai skills", "built-in skill", "built in skill", "copy a skill",
                "duplicate a skill", "my skills", "skill list", "reads only",
                "changes notes", "last run of a skill", "undo a skill run", "undo the run",
            ),
            "body": (
                "Library, Skills lists every skill.\n"
                "## Find a skill\n- Filter All skills, Yours or Built-in, each with its count.\n"
                "- The sort button (arrows) orders by Yours first, Name A to Z or Recently run.\n"
                "- A card says if it Changes notes and how its last run went; press it for its steps and tools.\n"
                "## Edit and run\n- Run shows on the card you point at and is in its ⋯; so is Edit on your own.\n"
                "- Duplicate copies any skill, built-in too, as your own. Delete has Undo.\n"
                "- Settings, Skills is where a skill is written and edited.\n"
                "- A run's What changed list in Chat has Undo on each change. Undo the run restores every note.\n"
                "- It shows what will go back first. A board item cannot be undone, and the list says so.\n"
                "- A muted line under the list says what the run used of its steps, tokens and seconds."
            ),
            "badge": {"label": "Library", "tab": "library"},
        },
        {
            "id": "ocr-engine",
            "keywords": (
                "ocr language", "reading language", "tesseract language", "install tesseract",
                "tesseract not working", "tesseract missing", "read again", "which engine",
                "language of the scan", "rapidocr", "ocr without tesseract", "do i need tesseract",
                "read russian text in a picture", "read japanese text in a picture", "reading languages",
                "choose rapidocr", "rapidocr instead of tesseract",
            ),
            "body": (
                "Text in pictures is read by RapidOCR, on this computer.\n"
                "## Get it\n- The Windows app comes with it. Elsewhere, Settings, Packages installs it with one press.\n"
                "- There is no other program to find.\n"
                "- The reader button's dot in the OCR workspace says whether the reader can read (green) or not (amber).\n"
                "- If it cannot, its menu names the cause and the way to mend it.\n## Languages\n"
                f"- It reads {ocr_packs.READ_WITH_NOTHING_ADDED}.\n"
                f"- More reading languages in Settings, Packages adds {ocr_packs.PACK_NAMES}.\n"
                f"- Each is one download ({ocr_packs.PACK_SIZES}). It shows its progress, can be stopped, and reads offline after that.\n"
                "- There is no language to choose: a page is tried with each one you added.\n"
                "## What it reads well\n- It reads print and neat handwriting. For joined-up handwriting choose an AI vision model.\n"
                "- A read it cannot do falls to another reader, which each reading names. Read again reads afresh.\n"
                "## Tesseract\n- If you already have that program, it is a choice in the same menu.\n"
                "- Its row in Settings, Packages sets whether it reads new pictures, and in which language.\n- RapidOCR reads them unless you chose Tesseract there, or saved it a language RapidOCR cannot read.\n"
                "- The workspace remembers the reader you chose."
            ),
            "badge": {"label": "Packages", "section": "extras"},
        },
        {
            "id": "time-and-recency",
            "keywords": (
                "dates in my notes", "time words", "this friday", "next friday",
                "saved recently", "recently saved", "lately", "last note", "latest note",
                "newest note", "newest notes", "what did i write", "what did i save",
                "recent notes", "out of date", "newer note", "older note",
                "that week", "follow-up", "week of", "made or changed", "edited that week",
                "when did we move", "when did it happen", "how long ago", "how long since", "how long have i had",
            ),
            "body": (
                "Ask and Chat read a note's time words as the note meant them.\n"
                "## Time words\n- \"this Friday\" in a note from two weeks ago is that Friday, with its date, not this week's.\n"
                "- The weekly digest reads them the same way.\n"
                "- A span reads whole: \"the week of 11 November\" or \"the weekend before the 3rd\".\n"
                "- So do \"the month of October\" and \"between 3 and 11 November\".\n"
                "- A note written earlier and edited in the span counts, with the day it changed.\n"
                "## Recent notes\n- \"What have I saved recently?\", \"what did I write lately\" or \"my last note\" lists newest notes first, each cited with its date.\n"
                "- This works with no AI model running, without searching for the words.\n"
                "- After a date answer the box says Ask a follow-up.\n"
                "- In \"what else did I do that week\" or \"what did I make or change that day\", that week carries over.\n"
                "## When a thing happened\n- With no AI model, \"when did we move house\" gets the day your note gives.\n"
                "- Where no note gives one, it quotes the nearest, with the day you wrote it.\n"
                "- A quote's day is the day of the note, not of the event: read the quote.\n"
                "- Notes that say it was done come first. A plan, a miss or a later correction is listed with them.\n"
                "- It shows three notes at most and says how many more mention it. Archived notes and drafts are left out.\n"
                "## Old information\n- A newer note on the same thing (\"my address is now ...\") wins; one line says what the older said.\n"
                "- A note that says how long it holds (\"until June\") gets a may-be-out-of-date line later."
            ),
            "badge": {"label": "Chat", "tab": "chat"},
        },
        {
            "id": "model-downloads",
            "keywords": (
                "download a model", "suggested downloads", "suggested models",
                "which model fits", "fits my computer", "fit my computer", "too big",
                "hugging face", "huggingface", "pull a model", "install a model",
                "gguf", "custom model", "model name", "get a model",
                "installed models", "remove a model", "uninstall a model", "free disk space",
            ),
            "body": (
                "Settings, Models, Suggested downloads lists models to download as cards grouped by purpose.\n"
                "## The cards\n- Groups are chat and filing, bigger machines, search, images and reading text, each with one starting pick.\n"
                "- A card shows size on disk, memory needed, what it is good at and whether it fits.\n"
                "- Fits is under 60% of memory, Tight up to 85%, and Too big more than that.\n"
                "- A graphics card that holds the model counts instead, and low free memory can make Fits Tight.\n"
                "- A size with a ~ is the unchecked download size; the starting pick is small and dependable, not benchmarked.\n"
                "- Tiles above show memory, free memory and graphics card; Edit corrects them.\n"
                "## Download\n- One button downloads it or puts it to use, with progress on the card.\n"
                "- Download waits until Ollama is installed and running; the cards show what fits either way.\n"
                "- To cancel a model download, press Cancel download there; Remove and Copy name are in its menu.\n"
                "- Hide models too big for this computer leaves out the ones that will not fit.\n"
                "- Download another model takes any Ollama model name or a Hugging Face link and says what it is before it downloads.\n"
                "- A card for a Hugging Face upload names its licence and links the model card.\n"
                "- Apache-2.0 covers the unsloth Gemma 4 and Qwen3-VL ones; EmbeddingGemma's Gemma terms need accepting.\n"
                "## Installed\n- Installed models shows the models you have as cards, with size on this computer and use.\n"
                "- A card's menu uses it, copies its name or removes it, unless it is in use.\n"
                "- A model changed since you downloaded it says so."
            ),
            "badge": {"label": "Models", "section": "models"},
        },
        {
            "id": "appearance-panel",
            "keywords": (
                "appearance panel", "pop out appearance", "change theme without closing settings",
                "see changes while i change them", "peek", "appearance in a panel",
                "settings keep closing", "quick appearance", "section strip",
            ),
            "body": (
                "The Appearance panel is Settings, Appearance beside the app, so you see each change as you make it.\n"
                "## Open and move\n- Use the command palette ({keys:palette}, Appearance), right-click the light and dark button, or Pop out in Settings, Appearance.\n"
                "- Pop out closes Settings and leaves the panel.\n"
                "- Drag its head to move it, to a screen edge to dock it, or drag the corner to resize.\n"
                "- Back to Settings or Bring it back here returns the page.\n- Esc closes the panel.\n"
                "## Inside it\n- The tabs jump to Themes, Colour, Text, Layout, Animated background or Motion, and it reopens on the last.\n"
                "- Peek, in the head, fades the panel so you can judge a colour on the app behind it.\n"
                "- A changed setting shows a small arrow that puts it back to its default."
            ),
            "badge": {"label": "Appearance", "section": "appearance"},
        },
        {
            "id": "object-move",
            "keywords": (
                "reorder", "drag to reorder", "custom order", "move a card", "change the order",
                "put in order", "alt arrow", "drag a note", "drag a document", "drag a board",
                "drag an image", "sort my own way", "copy a note", "paste a note", "copy a card",
                "paste into chat", "paste on a board", "tray", "drag a card to chat", "drag a note onto a board",
                "carry a card", "hold a card", "own order", "my own order", "own way", "my own way",
                "submenu", "side menu", "menu with an arrow", "text and description",
                "order my notes", "arrange my notes", "arrange notes", "put my notes in order", "rearrange",
            ),
            "body": (
                "Drag a card to put a list in your own order: Notes, and Library's Documents, Boards and maps, Images and Files.\n"
                "## Reorder\n- Take the left grip, or hold still, then move. Moving at once selects text, so press those words and hold to retry.\n"
                "- A picture needs no wait. On a phone, hold until it lifts.\n- The sort then reads Custom order.\n"
                "- Drop it where it started, or press Escape, and nothing changes.\n- A notice has Undo.\n"
                "- In Custom order, a line above and the card's menu say how to move.\n"
                "- Focus a card and press Alt+Up or Alt+Down, or use Move up and Move down in its menu.\n"
                "## Copy\n- Press Ctrl+C (Cmd+C on a Mac) on a focused card, or Copy card in its menu.\n"
                "- Ctrl+V attaches it in chat, puts it on a whiteboard, or writes its link in a note or document.\n"
                "- In a reminder it writes the title.\n"
                "## Carry\n- Hold and drag it onto chat, an open note or document, a whiteboard, reminder box or tray.\n"
                "- Rest on a page tab half a second to open it.\n"
                "- Drop a note on a category or space to file it, with Undo.\n"
                "- Chat sources and diagrams carry too (a diagram writes ![[Title]])."
            ),
            "badge": {"label": "Library", "tab": "library"},
        },
        {
            "id": "movable-panels",
            "keywords": (
                "move a panel", "move a popup", "drag a panel", "drag a popup",
                "resize a panel", "resize a popup", "make a panel bigger",
                "panel in the way", "popup in the way", "reset a panel",
                "movable", "resizable", "panel size", "dock a panel", "snap a panel",
                "panel back in the middle", "panels open where you left them",
                "remember panel position", "remember panel size", "panel position",
                "forget panel position",
            ),
            "body": (
                "With a mouse, any panel with a title row can sit where you want it. That includes the agent, Find anything, Statistics and Settings.\n"
                "## Move and size\n- Drag its head to move it and any edge or corner to resize it.\n"
                "- The head always stays on screen, and the content scrolls inside.\n"
                "- A moved or docked panel drops the backdrop, so the app beside it works.\n"
                "- A click outside shuts an untouched centred panel.\n"
                "- Tab to the corner mark, then arrow keys move 16 pixels, Shift and arrows resize and Home resets.\n"
                "## Remembered place\n- Each panel keeps its place and size on this computer. The switch is Panels open where you left them.\n"
                "- It is in Settings, Appearance. Off, every panel opens in the middle.\n"
                "- The Panel position button docks left, right or bottom, fills the window or puts it back in the middle.\n"
                "- Its menu also turns remembering off, and a double-click on the head puts the panel back.\n"
                "- A double-click on the corner mark puts only the size back.\n"
                "## Dock it\n- Drag the head to a screen edge to dock it. An outline shows the zone, and letting go fills it.\n"
                "- Zones are left or right half, bottom half, a quarter at some corners and the whole window at top middle.\n"
                "- A half dock moves the app aside. Drag its inner edge to set how deep it is.\n"
                "- Move the app aside turns that off, in that menu or in Settings, Appearance.\n"
                "- A corner dock, or less than 640 pixels beside the panel, never moves the app.\n"
                "## Head and minimise\n- A head reads: its buttons, help, more, minimise, Close.\n"
                "- Minus, or Shift and Escape, makes a panel a pill at bottom left, above the chat box or status bar.\n"
                "- The pill keeps what you typed and brings it back, and its x closes it.\n"
                "- On a phone or any touch screen panels stay as sheets."
            ),
            "badge": {"label": "Appearance", "section": "appearance"},
        },
        {
            "id": "accessibility",
            "keywords": (
                "accessibility", "accessible", "screen reader", "zoom the app",
                "browser zoom", "200%", "400%", "keyboard only", "single key",
                "single-key", "speech input", "voice control", "toast", "toasts",
                "covering the button", "message covering", "larger text", "bigger text",
            ),
            "body": (
                "The app works at 200% and 400% browser zoom. On a short window Chat flows as a page, and sub-tab strips scroll so a focused control stays in view.\n"
                "## Settings\n- Settings, Appearance has High contrast, Motion, Interface animations, Text size and Zoom.\n"
                "- Turn off Single-key shortcuts (Settings, Keyboard shortcuts) so speech input or a stray key cannot act.\n"
                "- That covers m, / and ? and other keys with no Ctrl or Alt.\n"
                "## Screen reader and keyboard\n- For a screen reader every tab has one main landmark, editors and panels have names, and resize grips say how wide a panel is.\n"
                "- After Notes or the Library loads or you filter it, one polite line says how many are shown, and the window title follows the view.\n"
                "- Every slider's number is a field: type a value and Enter applies it, Esc puts it back.\n"
                "- Arrow keys step it, and Shift steps by ten.\n"
                "- A message's buttons are one Tab stop: Left, Right, Home and End move among them.\n"
                "- A notice moves clear of the field in use, Send and the page title, or fades and lets clicks through."
            ),
            "badge": {"label": "Appearance", "section": "appearance"},
        },
        {
            "id": "mind-map-study",
            "keywords": (
                "study the map", "study mode", "revise", "revision", "recall",
                "flashcards", "quiz me on my map", "test myself", "memorise",
                "build up branch by branch", "reveal a map step by step", "present a map from the centre",
            ),
            "body": (
                "On a mind map, press the arrow beside Present: Study the map goes full screen and asks one branch at a time.\n"
                "## Study\n- What is under it stays hidden until you press Show (or Enter). Then Knew it or Not yet marks it and moves on.\n"
                "- Branches with topics under them are asked, then each topic with a note: its note is the answer on Show.\n"
                "- Nothing on the map changes.\n"
                "- Marks are kept for that map on this device. The next run shows what you missed, then what is due (1 day to 2 months).\n"
                "- New ones come last. The palette's Study the map in map order asks in map order.\n"
                "- The end says how many you recalled.\n"
                "- Esc stops.\n"
                "## Build up\n- Build up branch by branch shows the centre, then each branch a level at a time.\n"
                "- Previous takes the last part away. End shows the whole map to take it apart, unchanged."
            ),
            "badge": {"label": "Library", "tab": "library"},
        },
        {
            "id": "board-comments",
            "keywords": (
                "comment", "comments", "edit a comment", "reply to a comment", "resolve a comment",
                "resolved comments", "comment thread", "link in a comment", "bookmark in a comment",
                "attach to a comment",
            ),
            "body": (
                "Right-click a card, sticky, shape or topic and choose Comment… for a thread on it; the count at its top right opens it again.\n"
                "## Comment actions\n- The count moves when covered and is a dot when small. If too small to press, use the menu. Hover or focus outlines the item.\n- Reply indents under a comment. Edit changes it in place; Enter keeps, Esc restores, and it says edited.\n"
                "- Resolve folds it under N resolved, and the corner counts only open ones. Delete removes it with its replies.\n"
                "## Write one\n- In the box, Attach adds a bookmark, note, document or board, / offers links, a bookmark, an emoji or the date, and [[ links a note.\n"
                "- A link alone on its line is a card: what kind of page it is, and what your bookmark of it kept. The web is not asked.\n"
                "- Enter posts, Shift+Enter breaks the line, and {keys:undo} takes back any change.\n"
                "- Threads are not exported."
            ),
            "badge": {"label": "Library", "tab": "library"},
        },
        {
            "id": "sticky-notes",
            "keywords": (
                "sticky", "sticky note", "stickies", "note colour", "note color", "sticky colour",
                "text box or note", "text box vs sticky", "paper colour",
                "bold in a sticky", "format a text box", "selection bar on a board",
                "text size for some words", "different font for some words", "colour some words", "highlight colour on a board",
            ),
            "body": (
                "Sticky notes and text boxes on a board.\n"
                "## Sticky or card\n- A note from your notebook is a card, not a sticky.\n"
                "- Its note button, or right-click, Open what this card shows, opens it in Notes; Show on board comes back.\n"
                "- A sticky (N, or the note on the tool dock) is paper: its colour, a lift, and a folded corner.\n"
                "- A text box (T) is words on the board, with no fill or edge; a dashed edge shows while it is empty, pointed at or selected.\n"
                "## Colour and shape\n- Select a sticky; its bar starts with Paper, seven colours (yellow, orange, pink, purple, blue, green, grey).\n"
                "- Other colours, and a text box's fill or edge, are under the bar's ... menu, Box.\n"
                "- The folded corner can be switched off for one note (Format panel, Folded corner) or as the board's default (View, Background, grid and page, Stickies).\n"
                "- Opacity under Fill in the Format panel (0 to 100) makes a sticky's or text box's fill solid or see-through.\n"
                "- Each change is one Undo step.\n"
                "## Writing and formatting\n- Typing in either, / offers lists, a to-do, headings, links and an emoji, and [[ links a note.\n"
                "- Select words while typing: the selection bar has bold, italic, strike, highlight, code, link and list.\n"
                "- Ctrl+B, Ctrl+I and Ctrl+K work too.\n"
                "- Text style (Aa) sets size, font, colour and highlight for the selected words, any colour included, kept as {{size=24|words}}.\n"
                "- Its last button opens the Format panel's Text tab for the whole box.\n"
                "- The box keeps markdown and shows it rendered once you finish (the bar's ... menu, Rendered markdown, to see the marks)."
            ),
            "badge": {"label": "Library", "tab": "library"},
        },
        {
            "id": "emoji-and-icons",
            "keywords": (
                "emoji", "emojis", "icon", "icons", "sticker", "stickers", "emoji picker",
                "icon picker", "insert an emoji", "insert an icon", "drag an icon", ":ph-",
                "symbol", "symbols", "insert a symbol", "special characters", "greek letters", "arrows",
                "skin tone", "emoji skin tone", "shortcode",
            ),
            "body": (
                "One picker holds every Phosphor icon and all 1,870 emoji, kept offline.\n"
                "## Pick one\n- Choose Emoji or Icons in the tab strip, search by name, related word (party) or shortcode, and press Enter.\n"
                "- The hands under the search set a skin tone.\n"
                "- The last Emoji group is Japanese emoticons (a shrug, a table flip).\n"
                "- Symbols is a third tab: arrows, maths, Greek, accents, currency, units, Roman numerals, box drawing and key caps.\n"
                "## On a board or map\n- The smiley on the tool dock, or Insert, Emoji and icons…, keeps it open. Press one to place it, or drag it.\n"
                "- An emoji lands as a sticker, an icon as a shape you can recolour. On a map topic, either becomes its icon.\n"
                "- Match all copies (Insert, Emoji and icons) makes copies look alike; Swap everywhere changes one everywhere.\n"
                "- Each is one Undo step.\n"
                "## In text\n- In a note or document, the note toolbar smiley, Insert or / puts one at the cursor.\n"
                "- An icon is written :ph-name: and shows as the icon in reading, Live and HTML export.\n"
                "- A document's Insert menu (and /) has Emoji or icon, Symbol, Equation and Calculator. The note editor strip has three of them.\n"
                "- {keys:palette} lists Emoji, Icons, Symbols and calculator over any text box; with none, a pick is copied.\n"
                "- Ctrl+; is emoji, Ctrl+Shift+; icons, Ctrl+' symbols, Alt+= equation and Ctrl+Shift+' calculator.\n"
                "- Chat's box has a smiley beside the mic (Emoji and Symbols) and the same Ctrl+; and Ctrl+'."
            ),
            "badge": {"label": "Library", "tab": "library"},
        },
        {
            "id": "mind-map-look",
            "keywords": (
                "central topic", "centre topic", "center topic", "main branch", "map levels",
                "hierarchy", "level style", "map style", "bigger centre", "core nodes",
                "solid fill", "topic style", "topic icon", "emoji on a topic", "icon picker",
            ),
            "body": (
                "A map draws calm until you pick a look: the centre large and solid, each main branch on a tint of its colour, deeper topics plain words.\n"
                "## Levels and themes\n- Enter on the centre adds a main branch.\n"
                "- Format, in the top bar, picks the hierarchy: Calm, Classic with a box round every topic, Outline with plain text on the lines, Boxed or Flat.\n"
                "- Under Topics, with For on The centre, Main branches or Sub-topics, set that level's size, weight, box, edge bar, fill, line and effect.\n"
                "- Colour every level gives each depth its own colour, and Legend draws the colours and markers in use.\n"
                "- Save look there names a map's whole look to apply to another map.\n"
                "- The arrow that folds a branch shows when you point at or select a topic; a folded one shows how many are inside, and pressing that opens it.\n"
                "## One topic\n- A topic's own size, shape or fill always beats its level's: the Text and Shape menus over a selected topic set them, and Fill offers Solid colour.\n"
                "- A topic's Effect, in its Shape group: a soft shadow, or a glow in its branch colour (No effect keeps one plain on a level that has one).\n"
                "- A topic's menu, Look, has Copy this topic's style and Paste style (Ctrl+Alt+C and V, onto every selected topic).\n"
                "- Use this look for its level hands the topic's look to every topic at its level.\n"
                "- Each is one Undo step.\n"
                "- A topic's icon: the Text menu's Icon row has eleven, and More icons and emoji… opens every Phosphor icon and about 470 emoji.\n"
                "- In a topic's text, bold, italic, code, an equation and a link written in Markdown draw as such; Ctrl+click opens a link."
            ),
            "badge": {"label": "Library", "tab": "library"},
        },
        #: Brief 69 (DOCUMENTS_PLAN 23, I1): run, preview and test, written
        #: from the run panel (documents-code.js), run-core.js's languages
        #: and the palette rows in DOC_COMMANDS.
        {
            "id": "code-run",
            "keywords": (
                "run code", "run a file", "run python", "run javascript", "run typescript",
                "typescript", "sql", "sqlite", "query", "p5", "p5.js", "sketch", "preview css",
                "preview svg", "svg", "unit test", "unit tests", "run tests", "unittest",
                "input()", "notebook data", "read my notes from code", "csv table", "query a csv", "run selection", "run cell", "output panel", "pyodide",
            ),
            "body": (
                "Run (Ctrl+Shift+Enter, beside Format) runs a code document in a sandbox with no network and none of your notes but those you pick.\n"
                "- A document whose text is Python, or named .py, offers Treat as Python once, in the bar at its foot. The x keeps it as it is.\n"
                "## Which files run\n" + "".join(f"- {line}\n" for line in runtable.summary()) +
                "## Run code\n- The Output panel under the editor shows what it prints, and its errors and their lines. Line N goes to the line.\n"
                "- JavaScript runs as it is (JSX becomes React.createElement calls). TypeScript runs with types removed, not checked.\n"
                "- SQL runs on a SQLite database made for the run, and each statement's result is a table.\n"
                "- A CSV the query names is a table (Sales 2026.csv is sales_2026). Its panel's Query as SQL selects its first 50 rows.\n"
                "- input() and prompt() read lines from the panel's Input box.\n"
                "- The arrow beside Run runs the selected lines and the cell at the cursor (between # %% markers).\n"
                "- Stop ends a run; one still going after two seconds is listed in Activity, whose Stop ends it too.\n"
                "## Notebook data\n- Notebook data is behind the arrow beside Run. The next run can read a CSV file (notebook.csv) or a tag's notes (notebook.notes).\n- It is read-only and leaves private notes out. Add an example writes the lines that read it.\n"
                "## Preview and tests\n- HTML, CSS (over a sample page), SVG and p5.js sketches show as a page; Live refreshes it as you type.\n"
                "- A CSV or TSV shows as a read-only table (first 500 rows). Grid edits a CSV or TSV as cells.\n"
                "- A file of only tests runs them: describe, it and expect, or unittest and test_ functions in Python.\n"
                "- Each test shows its time and failures are underlined. Beside a program, only Run tests runs them.\n"
                "- F5 debugs; see the debugger."
            ),
            "badge": {"label": "Library", "tab": "library"},
        },
        #: L328 and L-documents-39: the csv and tsv grid (documents-csvgrid.js), in the words of its buttons and menu rows.
        {
            "id": "csv-grid",
            "keywords": (
                "csv grid", "grid", "csv", "tsv", "table editor", "sort a column", "sort the file",
                "filter rows", "header row", "resize a column", "paste cells", "paste into a table",
            ),
            "body": (
                "Grid edits a CSV or TSV as cells.\n"
                "## Edit cells\n- Tab and the arrows move, and Enter goes down. Alt+Enter breaks a line inside a cell.\n"
                "- Add and Delete row and column act on the cell you are in (Delete is in the bar's ⋯ menu). Ctrl+Z undoes.\n"
                "- Pasting tabbed text fills cells from the one you are in, adding rows and columns as needed, as one undo step.\n"
                "- Every edit changes the text, and Escape goes back to the text.\n"
                "## Sort, filter and size\n- A column's name sorts the view (A to Z, Z to A, then file order) and never changes the file.\n"
                "- The column's ⋯ menu has Sort the file, which rewrites the rows and can be undone.\n"
                "- Filters adds a box under each name that hides the rows without that text; they stay in the file.\n"
                "- Header row says whether row 1 is the header, kept for this document.\n"
                "- Drag a column's edge to resize it, or focus the edge and press Left or Right (Home resets it); widths are not saved."
            ),
            "badge": {"label": "Library", "tab": "library"},
        },
        #: Brief 70 (DOCUMENTS_PLAN 23, I2): the debugger, written from the
        #: Debug tab (documents-code.js, `docDebugView`), the gutter
        #: (`docDebugExtension`) and the palette rows in DOC_COMMANDS.
        {
            "id": "debugger",
            "keywords": (
                "debug", "debugger", "debugging", "breakpoint", "breakpoints", "step over",
                "step in", "step into", "step out", "watch", "watch expression", "call stack",
                "variables", "conditional breakpoint", "f5", "f9", "f10", "f11", "bdb",
            ),
            "body": (
                f"Debug runs a {runtable.debugged('or')} document to its first breakpoint and stops there.\n"
                "## Breakpoints\n- Click beside a line number (or press F9 on the line) for a breakpoint; right-click it to add a condition, and it stops only when that is true.\n"
                "- A document keeps its breakpoints on this device after a reload.\n"
                "## Start and step\n- Press F5, Debug under the arrow beside Run, or Start debugging in the panel's Debug tab. The stopped line is lit.\n"
                "- F10 steps over a line, F11 while debugging goes into a call, Shift+F11 out of the function.\n"
                "- F5 continues and Shift+F5 stops, a plain run too. While it runs, the same five are buttons at the top of the tab.\n"
                "## What the tab shows\n- Variables shows the frame's names, then Globals. Lists, dicts and objects open three levels down, as does a Watch.\n"
                "- Watch evaluates what you type at each stop. The Call stack rows go to their line, and Breakpoints lists them.\n"
                "- An error nothing catches stops on the line that raised it, with its traceback and the frame's variables.\n"
                "## Tests and limits\n- A file of only tests, or a JavaScript or TypeScript file with tests, debugs through its tests.\n"
                "- A breakpoint inside a test stops there, and the Tests tab lists each result.\n"
                "- Python's input() asks in the panel mid-run.\n"
                "- Python debugging needs a window with SharedArrayBuffer, which the app's own has.\n"
                "- JavaScript is stepped by an ES5 interpreter, so newer syntax (classes, async, generators) is rewritten for it, and what it lacks (Map, Set) is added.\n"
                "- A script that uses the page debugs against a stand-in document, so nothing is drawn."
            ),
            "badge": {"label": "Library", "tab": "library"},
        },
        #: INBOX 788: the code panel beside a code file's editor, written from
        #: documents-codekit.js and its markup (`#doc-code-side`).
        {
            "id": "code-panel",
            "keywords": (
                "snippet", "snippets", "code snippet", "code library", "code modules",
                "save snippet", "insert snippet", "code panel", "coding assistant",
                "explain code", "explain this code", "refactor", "write tests for",
                "sections", "text sections", "section library", "ready-made blocks",
                "meeting notes block", "insert a section", "save a section",
            ),
            "body": (
                "Assistant (beside Run, on a code document) and Snippets (in the ⋯ menu) open the code panel beside the editor, a sheet on a phone.\n"
                "## Assistant\n- The Assistant tab works on the selected lines, or the whole file: Explain, Fix (the problem at the cursor), Write tests, Refactor.\n"
                "- Or type a question below them. Sent empty, it flags the field. A how-to about the app also offers How to do that in the app.\n"
                "- A change comes back as a diff: Apply puts it in the editor, where one Ctrl+Z takes it out, and Reject leaves the file alone.\n"
                "- With no model, Fix applies the quick fix. Find uses and Rename act on the name at the cursor and never need one.\n"
                "- A question those tools answer runs the tool: format, run tests, where a name is used, symbols.\n"
                "- Any other goes to “{name:pkgTools}” if installed; otherwise a Needs a model line links to Settings.\n"
                "- Explain, Write tests, Refactor and the selection bar's Ask row ({keys:inlineAi}) stay on screen, disabled, and a press says why.\n"
                "## Snippets\n- The Snippets tab holds ready-made code and your own; a row goes in at the cursor, or drag it into the text.\n"
                "- Tab walks a built-in row's stops.\n"
                "## Sections\n- In a text document the same panel is Sections (the document's ⋯ menu, Sections, or {keys:palette}).\n"
                "- It holds ready-made blocks: a meeting block, a risk table or a callout, with today's date filled in and prompts Tab walks.\n"
                "- A row goes in at the cursor or where you drop it, with blank lines round it. One Ctrl+Z takes it out.\n"
                "- Save keeps the selected text as a section of your own."
            ),
            "badge": {"label": "Library", "tab": "library"},
        },
    ]
)
MID_TOPICS.extend(MID_LATE_TOPICS)
