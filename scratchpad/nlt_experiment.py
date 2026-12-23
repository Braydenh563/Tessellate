"""L-chat-852: Natural Language Tools (arXiv 2510.14453) against JSON tool calls, timed.

Words: the model writes "name: YES|NO" for every tool. JSON: the server's own tool calling.
Run against any OpenAI-shaped server: URL=http://127.0.0.1:8080/v1 MODEL=name PYTHONPATH=src python scratchpad/nlt_experiment.py
"""

import json
import os
import re
import statistics
import time
import urllib.request

from tessellate.ai import tools, wiring

URL = os.environ.get("URL", "http://127.0.0.1:8080/v1")
MODEL = os.environ.get("MODEL", "local")
#: request -> the tool it needs ("none": no tool).
CASES = [
    ("How many notes do I have?", "count_notes"),
    ("Find what I wrote about the boiler", "search_notes"),
    ("Open note 12 and read it to me", "get_note"),
    ("Save a note that the gate code is 4411", "create_note"),
    ("Change note 3 so it says Friday instead of Monday", "edit_note"),
    ("Tag note 7 with garden", "tag_note"),
    ("Pin note 5", "pin_note"),
    ("Remind me to ring the plumber tomorrow at 9", "set_reminder"),
    ("What reminders have I got coming up?", "list_reminders"),
    ("Delete note 9", "delete_note"),
    ("What tags do I use?", "list_tags"),
    ("Move note 4 into the Work category", "move_note"),
    ("Start a new document called Trip plan", "create_document"),
    ("Search the web for the Bristol ferry times", "web_search"),
    ("What is 17.5% of 240?", "calculate"),
    ("Add a task: renew the passport", "create_task"),
    ("What is on my to-do list?", "list_tasks"),
    ("Hello, how are you?", "none"),
    ("Thanks, that's all for now", "none"),
    ("Is the dentist note pinned? Look it up", "search_notes"),
]


def post(body: dict) -> tuple[dict, float]:
    request = urllib.request.Request(f"{URL}/chat/completions", json.dumps(body).encode(), {"Content-Type": "application/json"})
    began = time.perf_counter()
    with urllib.request.urlopen(request, timeout=600) as reply:  # noqa: S310  # the local server
        return json.load(reply), time.perf_counter() - began


def main() -> None:
    wiring.register()
    offered = [n for n in dict.fromkeys(want for _, want in CASES) if n in tools.TOOLS]
    specs = tools.compact_schemas(
        [{"type": "function", "function": {"name": n, "description": tools.TOOLS[n].description, "parameters": tools.TOOLS[n].parameters}} for n in offered]
    )
    listing = "\n".join(f"- {s['function']['name']}: {s['function']['description']}" for s in specs)
    words = (
        "You pick tools for a notes app. The tools:\n" + listing + "\nFor EVERY tool above, in order, write its name, a colon, then YES if the request needs it or NO if not. "
        "For example, if only search_notes were needed:\n" + "\n".join(f"{n}: {'YES' if n == 'search_notes' else 'NO'}" for n in offered)
    )
    rows = {"json": [], "words": []}
    for question, want in CASES:
        base = {"model": MODEL, "temperature": 0, "messages": [{"role": "user", "content": question}]}
        system = {"role": "system", "content": "You are a notes app assistant. Call a tool only when the request needs one."}
        reply, took = post({**base, "messages": [system, *base["messages"]], "tools": specs, "max_tokens": 200})
        calls = [c["function"]["name"] for c in reply["choices"][0]["message"].get("tool_calls") or []]
        rows["json"].append((took, (calls[:1] or ["none"])[0] == want, calls == ([] if want == "none" else [want]), reply["usage"]))
        reply, took = post({**base, "messages": [{"role": "system", "content": words}, *base["messages"]], "max_tokens": 300})
        text = reply["choices"][0]["message"].get("content") or ""
        yes = [n for n in offered if re.search(rf"\b{n}\b\W*:?\W*YES\b", text, re.I)]
        rows["words"].append((took, (yes[:1] or ["none"])[0] == want, yes == ([] if want == "none" else [want]), reply["usage"]))
        print(f"{want:16} json={calls or 'none'} words={yes or 'none'}", flush=True)
    for arm, done in rows.items():
        print(
            f"{arm:5} first pick right {sum(r[1] for r in done)}/{len(done)}, exactly right {sum(r[2] for r in done)}/{len(done)}, "
            f"median {statistics.median(r[0] for r in done):.1f}s, prompt {statistics.median(r[3]['prompt_tokens'] for r in done):.0f} "
            f"reply {statistics.median(r[3]['completion_tokens'] for r in done):.0f} tokens"
        )


if __name__ == "__main__":
    main()
