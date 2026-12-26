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
        "In Agent mode, with web search on (Settings, Web search), the assistant can browse.\n"
        "## What it does\n- It opens a page in the Web panel, reads it, follows links, finds words and goes back.\n"
        "- The page it reads is the page you see in the panel.\n"
        "- By hand, the reader has the page's links, Find in this page and Results.\n"
        "## What is sent\n- Opening and following send a request, with the same switch and address checks as searching.\n"
        "- Once a page is read in a turn, each further open or follow waits on a card.\n"
        "- Reading, finding and going back use the page already held and send nothing.\n"
        "- A page is someone else's words: Atlas reads it as data and never follows instructions in it.\n"
        "- An MCP client you connected sees the same tools while web search is on."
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
        "Settings, Tools it can use, Use these tools from another app gives a snippet for an MCP client.\n"
        "## Paste the snippet\n- MCP is a standard way for an app such as Claude Desktop to use another program's tools.\n"
        "- That app can read your notes (never a private one) and use your skills as prompts.\n"
        "- The server runs on this computer with the tools you allow Atlas.\n"
        "- VS Code takes it in .vscode/mcp.json, under \"servers\".\n"
        "- The packaged app starts it with --mcp, or run python -m tessellate.mcp_server --print-config.\n"
        "- It reads only until you tick Let that app add and change notes.\n"
        "- Then it writes notes and documents only, never settings or reminders; deleting is never offered.\n"
        "## Links and sign-in\n- Make a link gives an app an address and its own token, shown once, and asks your password.\n"
        "- Categories and Tags limit it to those notes only; Revoke stops it.\n"
        "- An app such as claude.ai can sign in with OAuth, waiting under Waiting to sign in.\n"
        "- From any signed-in device, check the short code, press Approve and type your password.\n"
        "- It works only on this computer unless other devices are allowed, and nothing goes elsewhere.\n"
        "- In Docker, the browser on the computer running it counts as this computer, except to run programs (docs/DOCKER.md).\n"
        "- An agent with a shell and no MCP client can run tessellate tool NAME --json.\n"
        "- Copy skill copies a SKILL.md for it."
    ),
}
REVIEW_QUEUE: dict = {
    "id": "review-queue",
    "title": "Review cards from your notes",
    "keywords": ("review", "spaced repetition", "flashcards due", "study queue", "review due cards", "memorise"),
    "badge": {"label": "Dashboard", "tab": "dashboard"},
    "body": (
        "Press {keys:palette} and choose Review due cards.\n"
        "## Review a card\n- Each card is a question your notes already answer, shown with the answer hidden; press Show answer, then Again, Hard, Good or Easy.\n"
        "- Again brings it back in ten minutes, and the others space it further out each time you get it right (one day, three days, then longer).\n"
        "## Fill the queue\n- Add a category's notes from the list at the foot of the sheet, or put one note in with Add to review in its menu (Undo takes them out).\n"
        "- The Cards due widget on the Dashboard counts what is due and opens the sheet.\n"
        "- Nothing leaves this computer; the app keeps only when each card is next due.\n"
        "- Words are read from the note, so a binned or private note drops out."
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
        "{keys:palette}, Compare two models blind (or Settings, Models, {name:testModels}) pits two installed models.\n"
        "- You can give each model its own short note.\n"
        "- Type a prompt or take one from the sample groups, and read two answers marked A and B.\n"
        "- Vote for A, for B or for neither and only then are the names shown; the scores add up per model under the sheet.\n"
        "- Both answers are written on this computer, and a vote can be undone."
    ),
}
LLAMA_ENGINE: dict = {
    "id": "llama-engine",
    "title": "Download and run llama-server",
    "keywords": ("llama-server", "llama.cpp", "gguf", "local engine", "download the engine", "one click engine"),
    "badge": {"label": "Models", "section": "models"},
    "body": (
        "{keys:palette}, Local engine llama-server: Download fetches llama.cpp's server once.\n"
        "## The download\n"
        "- It is one fixed llama.cpp release, kept only if it arrives unchanged; the Offline lock refuses it.\n"
        "- It uses the graphics card when it can, and the processor when it cannot.\n"
        "- For another release, paste its address and SHA-256 from llama.cpp's releases, then Download.\n"
        "## Running it\n"
        "- Start runs it on this computer only, on a .gguf model file you name; Stop and Remove undo those steps, and the program stops when the app closes."
    ),
}
LLAMA_ENGINE_META = {
    "title": "Download and run llama-server",
    "path": "Command palette, Local engine llama-server",
}
MODEL_BLIND_META = {
    "title": "Compare two models blind",
    "path": "Settings, Models, {name:testModels}",
    "target": "bench-box",
}
MCP_OUTSIDE: dict = {
    "id": "mcp-outside",
    "title": "Use tools from another program",
    "keywords": ("mcp server", "outside tools", "mcp tools", "use an mcp server", "plug in a tool"),
    "badge": {"label": "Tools it can use", "section": "tools"},
    "body": (
        "Settings, Tools it can use, Tools from another program adds an MCP server.\n"
        "- An MCP server is a program that offers tools.\n"
        "- Give its name and start command, press Refresh, then tick the tools Atlas may use.\n"
        "- Every tool is off until you tick it, every use asks first on a card, and what a tool returns is read as data, never as orders.\n"
        "- It starts the program on this computer only, and the Offline lock turns every outside tool off."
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
            "Two switches sharpen a search, both off until you turn them on.\n"
            "## Shorter wording\n- In Settings, Web search, Also search a shorter wording of my question sends up to two rewrites.\n"
            "- Filler words are cut and the main word swapped for a close one; answers merge by page.\n"
            "## Re-rank results\n- Settings, Search and index, Re-rank search results with the helper model orders the top 20 hits.\n"
            "- It reads titles and lines once, blended with the usual order, so a wrong guess never hides a result.\n"
            "- It adds one short model call; with no model running, search is unchanged.\n"
            "- Re-ranked results say so in their reason, and the first answer is never held back."
        ),
    },
    {
        "id": "import-files",
        "keywords": ("import attachments", "evernote attachments", "images from notion", "files from obsidian", "import files"),
        "badge": {"label": "Import & export", "section": "data"},
        "body": (
            "Importing from another app keeps the files a note carries.\n"
            "- That means an Evernote attachment, or an image a Notion or Obsidian note points at in the export.\n"
            "- They come along as the note's attachments, and the import summary counts them."
        ),
    },
    {
        "id": "change-password",
        "keywords": ("change my password", "how do i change my password", "new password"),
        "badge": {"label": "Account & security", "section": "account"},
        "body": (
            "Settings, Account & security, Password and recovery: type your current password, the new one twice, and press Change password.\n"
            "- It needs at least {limit:password_min} characters, and an easy one gets a warning.\n"
            "- Private notes move across to the new password.\n"
            "- It asks for the current one because an unlocked screen does not prove you know it."
        ),
    },
    {
        "id": "skill-backup",
        "keywords": ("backup before a skill", "skill snapshot", "undo a skill", "skill run backup"),
        "badge": {"label": "Import & export", "section": "data"},
        "body": (
            "Before a skill that can write to your notes runs, the app takes a backup (Settings, Import & export, Backups; the list labels it Before a skill run).\n"
            "- It keeps at most one every 30 minutes and drops them after a day."
        ),
    },
]
EXTRA_META: dict = {
    "change-password": {"title": "Changing your password", "path": "Settings, Account & security, Password and recovery"},
    "search-wording-rerank": {"title": "Sharper search switches", "path": "Settings, Web search and Settings, Search"},
    "skill-backup": {"title": "Backup before a skill", "path": "Settings, Import & export, Backups"},
    "import-files": {"title": "Files in an import", "path": "Settings, Import & export, Import from another app"},
}
