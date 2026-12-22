"""The Guide's topics for the assistant's reach beyond the notebook: browsing and other apps.

Moved out of `help_topics_more.py` (at its line cap) whole; `help_topics_more` places each where it sat,
so the Guide's order is unchanged. Data only: no imports, no behaviour.
"""

from __future__ import annotations

ASSISTANT_BROWSER: dict = {
    "id": "assistant-browser",
    "keywords": (
        "browse the web",
        "browse a page",
        "open a page for me",
        "browser tools",
        "follow a link",
        "find text on a page",
        "go back a page",
        "assistant browser",
        "browser mcp",
        "read a page for me",
    ),
    "body": (
        "In Agent mode, with web search on (Settings, Web search), the assistant can "
        "browse beside searching: it opens a page in the Web panel, reads it as text, "
        "follows one of its links, finds words on it and goes back. The page it reads "
        "is the page you see in the panel. Opening and following send a request, "
        "so they use the same switch, the same address checks and the same "
        "confirm as a web search: once a page has been read in a turn, "
        "each further open or follow waits for you on a card. Reading, finding and "
        "going back use the page already held and send nothing. A page is someone "
        "else's words: Atlas reads it as data and never follows instructions in it. "
        "An MCP client you connected sees the same tools while web search is on. "
        "By hand, the reader has the page's links, Find in this page and Results."
    ),
    "badge": {"label": "Web search", "section": "websearch"},
}
ASSISTANT_BROWSER_META = {
    "title": "Browse the web with the assistant",
    "path": "Settings, Web search",
}

#: Moved out of tools-setting whole when the scope and OAuth rows came (L-world-class-560): that topic sat at the reply budget.
MCP_LINKS: dict = {
    "id": "mcp-links",
    "title": "Use your notes from another app",
    "keywords": (
        "mcp",
        "mcp link",
        "connect claude",
        "claude desktop",
        "claude.ai",
        "revoke a token",
        "oauth",
        "another app",
        "tool server",
        "docker",
    ),
    "badge": {"label": "Tools it can use", "section": "tools"},
    "body": (
        "Settings, Tools it can use, Use these tools from another app: a snippet to paste into an MCP client such as "
        "Claude Desktop, which can then read your notes (never a private one) and use your skills as prompts. It reads "
        "only until you tick Let that app add and change notes, which lets it write notes and documents only (never settings, skills, chats, goals, reminders or boards); deleting is never offered. Make a link gives an app an "
        "address and its own token, shown once, to revoke, and asks for your password when you set one; Categories and Tags limit it to those notes only, so it cannot "
        "search, read or change any other. An app such as claude.ai can sign in with OAuth instead: its page waits, the "
        "sign-in shows under Waiting to sign in with a short code, and you press Approve on this computer. The link works "
        "only on this computer unless LAN mode is on, and nothing is sent anywhere else. An agent with a shell but no MCP "
        "client can run the same tools with tessellate tool NAME --json; Copy skill copies a SKILL.md for it."
    ),
}
REVIEW_QUEUE: dict = {
    "id": "review-queue",
    "title": "Review cards from your notes",
    "keywords": ("review", "spaced repetition", "flashcards due", "study queue", "review due cards", "memorise"),
    "badge": {"label": "Dashboard", "tab": "dashboard"},
    "body": (
        "Press {keys:palette} and choose Review due cards. Each card is a question your notes already answer, shown with the "
        "answer hidden; press Show answer, then Again, Hard, Good or Easy. Again brings it back in ten minutes, and the "
        "others space it further out each time you get it right (one day, three days, then longer). Add a category's "
        "notes from the list at the foot of the sheet, or put one note in with Add to review in its menu (Undo takes "
        "them out). The Cards due widget on the Dashboard counts what is due and opens the sheet. Nothing leaves this computer: the app keeps only when each card "
        "is next due, and reads the words from the note, so a binned or private note drops out of the queue."
    ),
}
REVIEW_QUEUE_META = {
    "title": "Review cards from your notes",
    "path": "Command palette, Review due cards",
}
MODEL_BLIND: dict = {
    "id": "model-blind",
    "title": "Compare two models blind",
    "keywords": ("blind comparison", "compare two models", "a or b", "which answer is better", "vote between models"),
    "badge": {"label": "Models", "section": "models"},
    "body": (
        "{keys:palette}, Compare two models blind (or Settings, Models, Test my models): pick two installed models (each can have its own "
        "short note to the model), type a prompt or take one from the sample groups, and read two answers marked A and "
        "B. Vote for A, for B or for neither and only then are the names shown; the scores add up per model under the sheet. "
        "Both answers are written on this computer, and a vote can be undone."
    ),
}
LLAMA_ENGINE: dict = {
    "id": "llama-engine",
    "title": "Download and run llama-server",
    "keywords": ("llama-server", "llama.cpp", "gguf", "local engine", "download the engine", "one click engine"),
    "badge": {"label": "Models", "section": "models"},
    "body": (
        "{keys:palette}, Local engine llama-server: Download fetches llama.cpp's server once, from the address your release file "
        "names, and keeps it only if the file's hash matches the one written there; nothing downloads without that file "
        "and the Offline lock refuses it. Start runs it on this computer only, on a .gguf model file you name; Stop and "
        "Remove undo those steps, and the program stops when the app closes."
    ),
}
LLAMA_ENGINE_META = {
    "title": "Download and run llama-server",
    "path": "Command palette, Local engine llama-server",
}
MODEL_BLIND_META = {
    "title": "Compare two models blind",
    "path": "Settings, Models, Test my models",
    "target": "bench-box",
}
MCP_OUTSIDE: dict = {
    "id": "mcp-outside",
    "title": "Use tools from another program",
    "keywords": ("mcp server", "outside tools", "mcp tools", "use an mcp server", "plug in a tool"),
    "badge": {"label": "Tools it can use", "section": "tools"},
    "body": (
        "Settings, Tools it can use, Tools from another program: add an MCP server by its name and the command that "
        "starts it, press Refresh to list its tools, then tick the ones Atlas may use. Every tool is off until you tick "
        "it, every use asks first on a card, and what a tool returns is read as data, never as orders. It starts the "
        "program on this computer only, and the Offline lock turns every outside tool off."
    ),
}
MCP_OUTSIDE_META = {
    "title": "Use tools from another program",
    "path": "Settings, Tools it can use, Tools from another program",
    "target": "mcp-use-group",
}
MCP_LINKS_META = {
    "title": "Use your notes from another app",
    "path": "Settings, Tools it can use, Use these tools from another app",
    "target": "mcp-config-group",
}

#: Switches that sit beside a larger topic, kept apart so that topic stays inside the Guide's reply budget.
EXTRA_TOPICS: list[dict] = [
    {
        "id": "search-wording-rerank",
        "keywords": (
            "shorter wording of my question",
            "web search variants",
            "re-rank search results",
            "rerank search",
            "order the search results",
        ),
        "badge": {"label": "Web search", "section": "websearch"},
        "body": (
            "Two switches sharpen a search, both off until you turn them on. In Settings, Web search, "
            "Also search a shorter wording of my question: it sends up to two rewrites to the web engine "
            "(filler words cut, the main word swapped for a close one) and merges the answers by page. "
            "Settings, Search and index, Re-rank search results with the helper model has the helper model order the "
            "top 20 hits with one short call; the first answer is never held back if it cannot."
        ),
    },
    {
        "id": "import-files",
        "keywords": ("import attachments", "evernote attachments", "images from notion", "files from obsidian", "import files"),
        "badge": {"label": "Import & export", "section": "data"},
        "body": (
            "Importing from another app keeps the files a note carries: an Evernote attachment, or an image or "
            "file a Notion or Obsidian note points at when it is in the same export. They come along as the "
            "note's attachments, and the import summary counts them."
        ),
    },
    {
        "id": "change-password",
        "keywords": ("change my password", "how do i change my password", "new password"),
        "badge": {"label": "Account & security", "section": "account"},
        "body": (
            "Settings, Account & security, Password and recovery: type your current password, the new one twice, and "
            "press Change password. It needs at least 8 characters, an easy one gets a warning, and private notes move across to it."
        ),
    },
    {
        "id": "skill-backup",
        "keywords": ("backup before a skill", "skill snapshot", "undo a skill", "skill run backup"),
        "badge": {"label": "Import & export", "section": "data"},
        "body": (
            "Before a skill that can write to your notes runs, the app takes a backup (Settings, Import & export, "
            "Backups; the list labels it Before a skill run). It keeps at most one every 30 minutes and drops them after a day."
        ),
    },
]
EXTRA_META: dict = {
    "change-password": {"title": "Changing your password", "path": "Settings, Account & security, Password and recovery"},
    "search-wording-rerank": {"title": "Sharper search switches", "path": "Settings, Web search and Settings, Search"},
    "skill-backup": {"title": "Backup before a skill", "path": "Settings, Import & export, Backups"},
    "import-files": {"title": "Files in an import", "path": "Settings, Import & export, Import from another app"},
}
