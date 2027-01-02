"""What a person does in the app, step by step, for device_check.py: each takes the page and a caller for its server.

No Windows in here, so each step runs on any machine against any served app:

    python packaging/device_day.py http://127.0.0.1:8781 [step...]
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
import time
import wave
from pathlib import Path

PASSWORD = "testpassword123"
NOTE = "The boiler man is Idris Vale, he comes on Thursdays and wants the loft hatch clear"
#: The button that turns down a question of a second start (frontend/js/onboarding.js).
QUESTION_NO = re.compile("^(User view|Not now)$")


def need(ok: object, words: str) -> None:
    if not ok:
        raise AssertionError(words)


def until(what, seconds: float, words: str):  # noqa: ANN001, ANN201
    end = time.time() + seconds
    while time.time() < end:
        got = what()
        if got:
            return got
        time.sleep(0.5)
    raise AssertionError(f"timed out after {seconds:.0f} s: {words}")


def tab(page, name: str) -> None:  # noqa: ANN001
    page.click(f"#tab-btn-{name}")
    page.wait_for_selector(f"#tab-btn-{name}.active", timeout=20_000)


def open_card(page) -> None:  # noqa: ANN001
    """The Capture card on Notes: its bar in the old design, the page's menu in the new one (an upgrade check meets both)."""
    tab(page, "notes")
    page.locator("#notes-more-menu > summary, #tab-notes .capture-bar-input").locator("visible=true").first.wait_for(timeout=20_000)
    if page.is_visible("#tab-notes .capture-bar-input"):
        page.click("#tab-notes .capture-bar-input")
    else:
        page.click("#notes-more-menu > summary")
        # The menu keeps those rows open from the last time; pressed again, the row over them would close them.
        add = page.locator("text=Add a note here").locator("visible=true")
        page.locator("text=Start a note here").locator("visible=true").first.wait_for(timeout=20_000)
        if not add.count():
            page.locator("text=Start a note here").locator("visible=true").first.click()
        add.first.click()
    page.wait_for_selector("[data-cc=body]", timeout=20_000)


def write(page, ask, words: str = NOTE) -> dict:  # noqa: ANN001
    """A note typed into the Capture card and saved."""
    open_card(page)
    page.fill("[data-cc=body]", words)
    page.click("[data-cc=save]")
    saved(page)
    return until(lambda: next((e for e in ask("/entries") if words in e["content"]), None), 30, "the note in the notebook")


def saved(page) -> None:  # noqa: ANN001
    """The card closes a moment after its note is in the notebook: a second one opened before that met the first."""
    page.wait_for_selector("[data-cc=body]", state="hidden", timeout=20_000)


def first_questions(page) -> list[str]:  # noqa: ANN001
    """What a first start asks, each answered with its quiet button (User view, Not now, Don't check), until 12 s pass without another."""
    asked: list[str] = []
    box = page.locator(".confirm-overlay")
    while len(asked) < 6:
        try:
            box.first.wait_for(state="visible", timeout=30_000 if not asked else 12_000)
        except Exception as wrong:  # noqa: BLE001  Playwright's own TimeoutError, not imported here
            if "Timeout" not in str(wrong):
                raise
            break
        asked.append(box.first.inner_text().strip().split("\n")[0])
        box.first.get_by_role("button", name=re.compile("^(User view|Not now|Don.t check)$")).click()
        box.first.wait_for(state="hidden", timeout=10_000)
    return asked


def search(page, typed: str, found: str) -> None:  # noqa: ANN001
    """Typed in the app's search (Ctrl+K, one box in both designs): a result says `found`."""
    tab(page, "notes")
    page.keyboard.press("Control+k")
    page.fill("#finder-input", typed)
    page.wait_for_selector("#finder-overlay", state="visible", timeout=20_000)
    page.wait_for_function("words => document.querySelector('#finder-overlay').innerText.includes(words)", arg=found, timeout=30_000)
    page.keyboard.press("Escape")
    page.wait_for_selector("#finder-overlay", state="hidden", timeout=20_000)


def chat(page, question: str, found: str, seconds: int = 90) -> str:  # noqa: ANN001
    """Asked in Chat as a person asks: the answer drawn, holding `found`."""
    tab(page, "chat")
    page.fill("#chat-input", question)
    page.press("#chat-input", "Enter")
    said = "() => [...document.querySelectorAll('#tab-chat .msg.assistant, #tab-chat .assistant')].map(e => e.innerText).join('\\n')"
    try:
        until(lambda: found.lower() in page.evaluate(said).lower(), seconds, "")
    except AssertionError:
        drawn = page.evaluate("() => document.querySelector('#tab-chat').innerText")[-600:]
        raise AssertionError(f"Chat did not say {found!r} within {seconds} s: {drawn}") from None
    return page.evaluate(said)


def remind(page, ask, words: str) -> dict:  # noqa: ANN001
    """A reminder in plain words on the Reminders tab."""
    tab(page, "reminders")
    if not page.is_visible("#reminder-magic"):  # a narrow window, and the new design, keep the form behind New reminder
        page.click("#reminders-new")
    # The new design has one form, whose first field reads the words (blend-days.js, `oneForm`).
    words_, add = page.locator("#reminder-magic, #reminder-text").locator("visible=true").first, page.locator("#reminder-magic-add, #reminder-add")
    words_.fill(words)
    add.locator("visible=true").first.click()
    stem = words.split(" in ")[0]
    return until(lambda: next((r for r in ask("/reminders") if stem.lower() in r["text"].lower()), None), 30, "the reminder in the notebook")


def questions_answered(page) -> None:  # noqa: ANN001
    """The questions a second start asks (a console window, a second backup folder), each turned down if it is up."""
    for _ in range(3):
        asked = page.locator(".confirm-overlay")
        if not asked.count():
            return
        asked.last.get_by_role("button", name=QUESTION_NO).click()
        page.wait_for_selector(".confirm-overlay", state="detached", timeout=20_000)


def settings(page, section: str, target: str) -> None:  # noqa: ANN001
    # A question holds the screen until it is answered, and no other comes while Settings is open. One can come up
    # in the moment Settings takes to open, so it is looked for on both sides (installed-pin, 2027-01-02).
    questions_answered(page)
    page.evaluate("([s, id]) => openSettingsModal(s, id)", [section, target])
    questions_answered(page)
    page.wait_for_selector(f"#{target}", state="attached", timeout=20_000)
    # In one go in the page: a list that is drawn again takes the element away between two calls.
    page.evaluate("""id => {
        for (let e = document.getElementById(id); e; e = e.parentElement) if (e.tagName === 'DETAILS') e.open = true;
        document.getElementById(id).scrollIntoView({ block: 'center' });
    }""", target)


def lan_held(page, words: str) -> str:  # noqa: ANN001
    """What Settings, Account says keeps other devices out, once it holds `words`."""
    settings(page, "account", "account-lan-held-text")
    read = "() => document.querySelector('#account-lan-held-text').textContent"
    return until(lambda: words in page.evaluate(read) and page.evaluate(read), 30, f"Settings saying {words!r}").strip()


#: Why the card may be missing: its script asked for or not, loaded or not, and how long that took.
NO_CARD = """() => ({
  overlay: document.querySelector('#lock-overlay').className, mode: document.querySelector('#lock-overlay').dataset.mode,
  asked: lazyModuleLoads.has('lockPrompt'), ran: ensureModule.ready.has('lockPrompt'),
  script: performance.getEntriesByType('resource').filter((e) => e.name.includes('lock-prompt')).map((e) => [Math.round(e.startTime), Math.round(e.duration)]),
  now: Math.round(performance.now()),
})"""


def password_card(page) -> None:  # noqa: ANN001
    """The lock card in prompt mode: one action's password."""
    try:
        page.wait_for_selector("#lock-password", state="visible", timeout=20_000)
    except Exception:  # noqa: BLE001 - said below, with what the page holds
        need(False, f"no password card: {page.evaluate(NO_CARD)}")
    page.fill("#lock-password", PASSWORD)
    page.click("#lock-submit")
    page.wait_for_selector("#lock-password", state="hidden", timeout=20_000)


def pin_set(page, ask, pin: str) -> None:  # noqa: ANN001
    settings(page, "account", "account-pin-new")
    page.fill("#account-pin-new", pin)
    page.fill("#account-pin-confirm", pin)
    page.click("#account-pin-set")
    password_card(page)
    page.wait_for_function("() => document.querySelector('#account-pin-status').textContent.includes('PIN set')", timeout=20_000)


def pin_forget(page, ask) -> None:  # noqa: ANN001
    settings(page, "account", "account-pin-forget")
    page.click("#account-pin-forget")
    password_card(page)
    page.wait_for_function("() => document.querySelector('#account-pin-forget').classList.contains('hidden')", timeout=20_000)


def pin_step(page, ask) -> None:  # noqa: ANN001
    pin_set(page, ask, "482915")
    pin_forget(page, ask)


#: One of each list the settings file merges, in the shapes Settings saves.
KEPT = {
    "skills": {"name": "Van check", "prompt": "List what the van needs before Friday."},
    "personas": {"name": "Dry clerk", "prompt": "Answer like a dry clerk, in one line."},
    "custom_templates": {"name": "Site visit", "content": "## Site visit\n\nWho:\nWhat:"},
    "writing_guides": {"name": "Plain letters", "when": "letter", "body": "Short words, one idea a line."},
}


def settings_file(page, ask) -> str:  # noqa: ANN001
    """Export settings, lose the lists, Import settings with the file it wrote: every one is back as it was."""
    ask("/preferences", {name: [item] for name, item in KEPT.items()}, method="PUT")
    settings(page, "data", "settings-file-export")
    said = "() => document.querySelector('#settings-file-status').textContent"
    if ask("/health")["desktop"]:  # the window writes it to the exports folder; a browser downloads it
        before = {f["filename"] for f in ask("/files/exports")["files"]}
        page.click("#settings-file-export")
        until(lambda: "Exported" in page.evaluate(said), 30, "Export settings saying what it wrote")
        now = ask("/files/exports")
        new = [f["filename"] for f in now["files"] if f["filename"] not in before]
        need(len(new) == 1, f"the exports folder has {new} new after Export settings")
        file = Path(now["path"]) / new[0]
    else:
        with page.expect_download(timeout=30_000) as got:
            page.click("#settings-file-export")
        file = Path(tempfile.mkdtemp()) / got.value.suggested_filename
        got.value.save_as(file)
    ask("/preferences", {name: [] for name in KEPT}, method="PUT")
    page.set_input_files("#settings-file-input", str(file))
    until(lambda: "changed" in page.evaluate(said), 30, "Import settings saying what changed")
    have = ask("/preferences")
    for name, item in KEPT.items():
        need(any(item.items() <= row.items() for row in have[name]), f"{name} came back as {have[name]}")
    return f"{file.name}: {page.evaluate(said)}"


def installed(ask, bundle: str, press, seconds: int = 900) -> str:  # noqa: ANN001
    """`press` starts a bundle's install; every package in it is here at the end."""
    ids = next(b["extras"] for b in ask("/extras?sizes=false")["bundles"] if b["id"] == bundle)
    press(ids)
    began, steps = time.time(), []

    def over() -> dict | None:
        now = ask("/extras?sizes=false")
        if now["step"] and now["step"] not in steps:
            steps.append(now["step"])
        items = {item["id"] for item in now["bulk"].get("items") or []}
        return now if set(ids) <= items and not now["running"] else None

    ended = until(over, seconds, f"{bundle} installing (last seen: {steps[-3:]})")
    here = {e["id"]: e["installed"] for e in ended["extras"] if e["id"] in ids}
    need(all(here.values()), f"{bundle} not installed: {here}; {ended['bulk'].get('items')}; {ended['outcome']}; {ended['log'][-8:]}")
    return f"{', '.join(ids)} installed in {time.time() - began:.0f} s"


def install(page, ask, bundle: str) -> str:  # noqa: ANN001
    """By its own Install button in Settings, Packages, and Install in the question it asks."""

    def press(_ids: list[str]) -> None:
        settings(page, "extras", f"extras-bundle-{bundle}")
        page.click(f"[data-packages-focus='bundle-install-{bundle}']")
        page.locator(".confirm-card").get_by_role("button", name="Install", exact=True).click()

    return installed(ask, bundle, press)


#: What the captions hear, and the words that must come back.
SPOKEN = "The quick brown fox jumps over the lazy dog. The harvest supper is on Saturday evening."
HEARD = ("fox", "dog", "saturday")


def speech(to: Path) -> bytes:
    """`SPOKEN` in this computer's own voice, as the page sends sound: 16 kHz, 16 bits, one channel."""
    import numpy as np  # here: the launchers' checks run without it

    wav = to / "spoken.wav"
    if sys.platform == "win32":
        script = (
            "Add-Type -AssemblyName System.Speech; $v = New-Object System.Speech.Synthesis.SpeechSynthesizer;"
            "$f = New-Object System.Speech.AudioFormat.SpeechAudioFormatInfo(16000, 'Sixteen', 'Mono');"
            f"$v.SetOutputToWaveFile('{wav}', $f); $v.Speak('{SPOKEN}'); $v.Dispose()"
        )
        done = subprocess.run(["powershell", "-NoProfile", "-Command", script], capture_output=True, text=True, timeout=120)
    elif sys.platform == "darwin":
        done = subprocess.run(["say", "-o", str(wav), "--data-format=LEI16@16000", SPOKEN], capture_output=True, text=True, timeout=120)
    else:
        done = subprocess.run(["espeak-ng", "-w", str(wav), SPOKEN], capture_output=True, text=True, timeout=120)
    need(done.returncode == 0 and wav.exists(), f"no voice here: {done.stderr[:300]}")
    with wave.open(str(wav)) as w:
        need(w.getsampwidth() == 2 and w.getnchannels() == 1, f"the voice spoke in {w.getparams()}")
        sound, rate = np.frombuffer(w.readframes(w.getnframes()), np.int16), w.getframerate()
    loud = int(np.abs(sound.astype(np.int32)).max(initial=0))
    print(f"the voice said {len(sound) / rate:.1f} s, its loudest sample {loud} of 32767", flush=True)
    need(len(sound) > rate and loud > 1000, "the voice here spoke silence, so the captions have nothing to hear")
    at = np.arange(0, len(sound), rate / 16000)  # espeak speaks at 22 kHz
    return np.interp(at, np.arange(len(sound)), sound).astype(np.int16).tobytes()


def caption(ask, sound: bytes) -> str:  # noqa: ANN001
    """The sound given to Live captions a step at a time, as the page does, then Stop: the note it leaves says the words."""
    run = ask("/voice/captions/start", {})
    step = run["sample_rate"] * 2 * run["step_ms"] // 1000
    began = time.time()
    for at in range(0, len(sound), step):
        ask(f"/voice/captions/{run['id']}/audio", sound[at : at + step])
    ended = ask(f"/voice/captions/{run['id']}/stop", {"save": True})
    took, long = time.time() - began, len(sound) / 2 / run["sample_rate"]
    lost = [word for word in HEARD if word not in ended["text"].lower()]
    need(not lost, f"{lost} not heard; the captions say {ended['text']!r} ({ended.get('error') or 'no reason given'})")
    need(ended["entry_id"], "Stop kept no note")
    return f"{run['model']} wrote {ended['text']!r} for {long:.1f} s of speech in {took:.1f} s"


def builtin_chat(ask) -> str:  # noqa: ANN001
    """The built-in model chosen in Settings, Models, then asked: words back, with their time."""
    chosen = ask("/models/provider", {"provider": "builtin", "base_url": ""})
    need(chosen["reachable"], f"the built-in model is not ready: {chosen['unreachable_hint']}")
    ask("/entries", {"content": NOTE})
    took, said = [], []
    for question in ("Who is the boiler man?", "Which day does the boiler man come?", "What does the boiler man want clear?"):
        began = time.time()
        got = ask("/chat", {"question": question}, seconds=600)
        took.append(time.time() - began)
        said.append(got["ai_response"].strip())
        need(got["answered_by"] == chosen["installed_models"][0]["name"], f"answered by {got['answered_by']!r}, not the built-in model: {said[-1]!r}")
    # So small a model misses now and then: one of the three from the note proves it reads and answers.
    need(any(word in line for line, word in zip(said, ("Idris", "Thursday", "loft"), strict=True)), f"nothing from the note in {said}")
    return f"{got['answered_by']} answered in {took[0]:.0f} s from nothing, then in {took[-1]:.0f} s: {said}"


def wrong(ask) -> list[str]:  # noqa: ANN001
    """The errors in Settings, Logs."""
    return [f"{r.get('logger')}: {r.get('message')}"[:300] for r in ask("/logs?limit=500") if str(r.get("level")).upper() in ("ERROR", "CRITICAL")]


def main() -> int:
    """Each step against a served app, in the Chromium that is here."""
    from playwright.sync_api import sync_playwright

    import device_check as dc

    base, steps = sys.argv[1].rstrip("/"), sys.argv[2:]
    ask = dc.signed_in(int(base.rsplit(":", 1)[1]))
    every = {
        "write": lambda: write(page, ask),
        "search": lambda: search(page, "boiler", "Idris Vale"),
        "chat": lambda: chat(page, "Who is the boiler man?", "Idris Vale"),
        "remind": lambda: remind(page, ask, "Ring the plumber in 2 minutes"),
        "pin": lambda: pin_step(page, ask),
        "settings-file": lambda: settings_file(page, ask),
        "captions": lambda: (install(page, ask, "captions"), caption(ask, speech(Path(tempfile.mkdtemp())))),
        "builtin": lambda: (install(page, ask, "builtinmodel"), builtin_chat(ask)),
        "errors": lambda: need(not wrong(ask), str(wrong(ask))),
    }
    failed = 0
    with sync_playwright() as play:
        browser = play.chromium.launch(executable_path=os.environ.get("CHROMIUM"))
        page = browser.new_page(viewport={"width": 1280, "height": 860})
        page.set_default_timeout(15_000)
        page.goto(base)
        dc.sign_in(page)
        for name in steps or [n for n in every if n not in ("captions", "builtin")]:
            try:
                print("PASS", name, json.dumps(every[name](), default=str)[:600], flush=True)
            except Exception as exc:  # noqa: BLE001 - every step reports
                failed += 1
                page.screenshot(path=str(Path(f"day-{name}.png")))
                print("FAIL", name, str(exc)[:1500], flush=True)
        browser.close()
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
