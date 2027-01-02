# Installing and running Tessellate

There are four ways in. Pick the one that fits.

| You want | Use |
| --- | --- |
| No terminal, on Windows | [The Windows installer](#windows-installer) |
| No terminal, on Linux | [The Linux package](#linux-package) |
| Any operating system, one command | [The launcher script](#launcher-script) |
| To manage the Python environment yourself | [Manual setup](#manual-setup) |

- [Windows installer](#windows-installer)
- [Linux package](#linux-package)
- [Launcher script](#launcher-script)
- [Manual setup](#manual-setup)
- [Docker](#docker)
- [Running it](#running-it)
- [Settings you can change before you start](#environment-variables)
- [Updating](#updating)
- [Uninstalling](#uninstalling)

## Windows installer

No terminal and no Python install are needed to run the app.

1. Download the latest `Tessellate-Setup-*.exe` from
   [Releases](https://github.com/Braydenh563/Tessellate/releases/latest).
2. Run it. Windows shows a blue "Windows protected your PC" screen, because
   this build is not code-signed yet. Click **More info**, then **Run anyway**.
   The installer copies the app into your own user folder: nothing
   system-wide, and no administrator prompt.
3. It adds a Start Menu shortcut, an optional desktop shortcut and a "Repair
   Tessellate" shortcut, then offers to start the app.

The app opens in its own window. A tray icon keeps it running when you close
the window. The tray menu brings it back, starts a note, a question or a search,
records a meeting, opens Reminders, Whiteboard, Background tasks, Settings or
the logs, hides the window to the tray, and restarts or quits the app. If
Settings, Packages shows the desktop window as installed but no tray icon
appears, reinstall that package from the same pane.

**Quick capture.** New note in the tray menu opens a small capture window. So
does a key from any program (Ctrl+Alt+N until you change it), on Windows and on
Linux under X11: Settings, Keyboard shortcuts, Capture from anywhere.

**Optional packages.** One page of the installer offers two boxes: voice notes,
and document import with scanned-PDF reading. Both are optional, and each can be
installed or removed later from **Settings, Packages**. Setup finishes at once and does
not wait on them: the app downloads the ones you ticked the first time it
opens, as a task in **Background tasks** with its progress and a Stop button.
Downloading them needs Python from
[python.org](https://www.python.org/downloads/) on the same computer; the
default options of its installer are enough. Without one, the app works and
those features stay off.

**Where your notes live.** In `%APPDATA%\Tessellate`, or `%APPDATA%\MemoryMap AI`
for an install made before the rename (it is kept, never moved). An update or a
reinstall leaves them alone, and so does uninstalling the app.

**Several machines.** The installer runs silently:
`Tessellate-Setup-<version>-windows-x86_64.exe /VERYSILENT /SUPPRESSMSGBOXES`.
A silent install downloads no optional packages unless you name them, for
example `/EXTRAS=documents,docx`. An MSI build for Group Policy exists in
`packaging/windows/installer.wxs`, but it is paused: its toolkit's new licence
terms stopped the release build, so releases carry the `.exe` only.

**The installer is a snapshot.** It does not update itself, and nothing
contacts GitHub until you ask: see [Updating](#updating).

**What the setup file is, and what it costs.**
`Tessellate-Setup-<version>-windows-x86_64.exe` is an ordinary Windows setup
program, built with [Inno Setup](https://jrsoftware.org/isinfo.php), a free tool
whose licence allows free and commercial use. You never need Inno Setup
yourself: it is used once, on the build machine, to make the file, and
nothing in the installed app calls it. The app does use the file: Settings,
About, Check for updates downloads the next release's setup program and runs it
silently over the old one, and `/VERYSILENT` is how a fleet install runs it. The
file is unsigned, so Windows asks you to click through once.

## Linux package

1. Download `Tessellate-*-linux-x86_64.tar.gz` from the same
   [Releases](https://github.com/Braydenh563/Tessellate/releases/latest)
   page and unpack it with `tar -xzf`.
2. Run `Tessellate` from the unpacked folder.

Use the tarball, not the `.zip` beside it. A zip does not reliably keep the
executable bit, so some archive managers unpack a launcher that will not
start. The window needs GTK and WebKit as system packages (on Debian and
Ubuntu: `python3-gi`, `python3-gi-cairo`, `gir1.2-gtk-3.0` and
`gir1.2-webkit2-4.1`). This build has no tray icon, so closing the window quits
the app. Your notes live in `~/.local/share/Tessellate` (or under
`$XDG_DATA_HOME`; `~/.local/share/MemoryMap AI` for an install made before the rename).

## Launcher script

**You need Python 3.11 or newer.** If you have never used a terminal, follow
these steps exactly. Every code block is a command to copy and paste.

### 1. Open a terminal

- **Windows:** press `Win`, type `PowerShell`, press Enter.
- **macOS:** press `Cmd`+`Space`, type `Terminal`, press Enter.
- **Linux:** usually `Ctrl`+`Alt`+`T`, or look for "Terminal" in your app menu.

### 2. Get the app

Either way ends in a folder called `Tessellate` (a copy cloned before the rename
is called `MemoryMap-AI` and works the same).

**With git:**

```bash
cd ~
git clone https://github.com/Braydenh563/Tessellate.git
cd Tessellate
```

**Without git:**

1. Open <https://github.com/Braydenh563/Tessellate> in your browser.
2. Click the green **Code** button, then **Download ZIP**.
3. Unzip it wherever you like.
4. In your terminal, type `cd ` (with a trailing space), drag the unzipped
   folder into the terminal window so it fills in the path, then press Enter.

You should now be inside the `Tessellate` folder. `ls` (macOS and Linux) or
`dir` (Windows) lists `start.sh`, `start-desktop.sh`, `start.bat`,
`start-desktop.bat` and `README.md`.

### 3. Run the launcher

- **Windows:** double-click `start-desktop.bat`, or type `start-desktop.bat` in
  the terminal. This opens the app in its own window. `start.bat` opens a
  browser tab instead.
- **macOS and Linux:** run `./start-desktop.sh` for the app's own window, or
  `./start.sh` for a browser tab.
- **The other actions, one double-click each:** `doctor` checks the machine
  and prints a fix for each problem, `reinstall` rebuilds the app's Python
  environment (it asks first; notes and settings are untouched), and `tools`
  is a menu of every launcher action. Each comes as `.sh` (macOS and Linux)
  and `.bat` (Windows).
- **The same, from inside the app:** Settings, About, Maintenance has Check
  this computer (the doctor's rows, in the installed app too), Reinstall on
  next start (the next launch through `start` rebuilds; notes untouched),
  Open the launcher logs, Make a desktop shortcut, Start with this computer (off
  until you turn it on; it runs in the background from your next sign-in), and
  Uninstall, which shows the steps and the command rather than removing anything
  itself.

The launcher builds a virtual environment, installs everything, starts the app
and opens <http://localhost:8000>. The first run takes a few minutes. After
that it goes straight to launching, and reinstalls only when
`requirements.txt` changes.

Every launch prints where it is running from, so you can find your way back:

```text
Installed at: /home/you/Tessellate
Next time:    open a terminal there and run ./start.sh again
```

**A first install needs the internet once.** The first setup downloads the
packages the app needs; after that Tessellate works offline. The Windows and
Linux installers and the Docker image already carry search by meaning; a copy
run from source asks before it downloads the model.

**Search by meaning comes with the installer.** The packaged Windows and Linux
apps carry the search model (BGE Small, 67 MB), the speech detection model
(Silero VAD, 2 MB) and ONNX Runtime, which runs both. Search by meaning works
from the first launch with no network, and nothing is downloaded. Settings,
Packages shows them as Comes with the app and can turn each off. This adds about
100 MB to the download and 200 MB on disk. The Windows installer is 175 MB and takes 426 MB once installed
(measured 2026-12-26).

**From source, it asks before it downloads.** The launcher installs `fastembed`
with the other requirements, and the model (about 70 MB from huggingface.co)
waits for a yes: the first time a saved note needs it the app asks once
(Download or No thanks). Settings, Search and index, Download search by meaning
turns it on later, and Settings, Background tasks shows it running; until then
search uses keywords. To avoid it, install [Ollama](https://ollama.com), run
`ollama pull nomic-embed-text`, and pick that model under Ollama embedding
model in the same place.

### Launcher options

`start.sh` and `start.bat` take the same flags in the same order, and
`start-desktop.sh` and `start-desktop.bat` pass them straight through.
`--help` prints this list with the path to your notes.

| Flag | What it does |
| --- | --- |
| `desktop` | Start in the app's own window instead of a browser tab |
| `--port N` | Serve on port N instead of 8000 |
| `--no-browser` | Start the server without opening a browser |
| `--no-update` | Skip the update step and run the code that is here now |
| `--reinstall` | Rebuild the virtual environment from scratch, then start |
| `--doctor` | Check this machine, print a table and exit |
| `--logs` | Open the launcher log folder and exit |
| `--shortcut` | Create a desktop shortcut for this launcher and exit |
| `--version` | Print the version and exit |
| `--help` | Show the list and exit |

**If it does not start, run `--doctor` first.** It prints one row per thing
that can stop a launch, with a tick or a cross and, for a cross, one line on
what to do: Python's version and path, whether the virtual environment can
import what the server needs, free disk where your notes are, whether the port
is free or already has Tessellate on it, the update setting and whether its
remote answers, your model provider, where your notes are and how big, and the
last error from the previous run's log. It exits 0 when everything checks out
and 1 when something needs fixing, and it works on a machine where the app
will not start.

Every run also writes `<your notes folder>/logs/launcher-<date>.log` and keeps
ten of them. `--logs` opens that folder.

## Manual setup

If you would rather not use the launcher:

```bash
# 1. A virtual environment
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate

# 2. Dependencies, then the app itself
pip install -r requirements.txt
pip install -e .                 # the dot matters: it means "this folder"

# 3. Optional: change where your notes live or where Ollama is
cp .env.example .env             # Windows: copy .env.example .env
```

The optional extras are easiest from **Settings, Packages**, which installs
and checks each one and needs no terminal. From a source install you can also
use pip:

```
pip install faster-whisper                # voice notes
pip install pywebview pystray Pillow      # the desktop window and its tray icon
pip install pypdfium2 Pillow              # read scanned PDFs
pip install "markitdown[pdf,docx,pptx]"   # import PDF, Word and PowerPoint
pip install "rapidocr>=3.10,<4" onnxruntime   # text in pictures
pip install sherpa-onnx                   # speaker labels by voice (its two models are a download)
pip install pywhispercpp==1.5.1           # live captions (its model is a download)
```

Text in pictures is read by RapidOCR, which needs no other program. The Windows
app comes with it; everywhere else it is one press in Settings, Packages. If you
already use Tesseract you can choose it there instead: that extra
(`pip install pytesseract Pillow`) needs the `tesseract` program on your PATH.

Without a reader, pictures simply do not get searchable text, and no upload fails.
Some extras are downloads rather than pip packages, so Settings, Packages is
the only place that fetches them: Run Python files (Pyodide), Tool calling
without Ollama (needle), Translate offline (Bergamot), A second grammar
checker (LanguageTool, about 252 MB, which also needs Java already
installed), the speaker label models (about 34 MB), the live captions model
(`tiny.en`, about 32 MB) and the French, German and Spanish spelling packs
(237 to 343 KB each). Each is pinned and checked against a sha256, and
kept in the data folder. The Windows Setup carries Tool calling without Ollama's
files, so ticking its box there needs no network. Live captions has builds for Windows x86_64, Linux
x86_64 and aarch64, and macOS on Apple silicon; elsewhere its row says "Not
for this computer" and captions use the Voice notes engine.

## Docker

For a server or a NAS. From the repository root, `docker compose up -d --build`,
then open `http://localhost:8000` and set a password there (or start with
`TESSELLATE_FIRST_PASSWORD=choose-one`).

- `TESSELLATE_BIND` is the address inside the container (the image sets
  `0.0.0.0`; a plain launch stays on `127.0.0.1`). `TESSELLATE_PORT` is the port
  (8000).
- `TESSELLATE_FIRST_PASSWORD` is used only while no password is set, is never
  logged and is removed from the process once read. Take it out of your compose
  file after the first start.
- Two volumes: `/data` (database, files, certificate, backups) and `/models`
  (downloaded models), so resetting a notebook never downloads a model again.
- The compose file publishes the port on the host's loopback only. For other
  devices, put a reverse proxy with TLS in front.
- Behind a reverse proxy, set `TESSELLATE_ALLOWED_HOSTS` to the public name it
  forwards (`memory.example.com`; several are comma-separated, names only).
  Without it the app answers 421 to a Host that is not the container's own. A
  page on that name, on port 443 or 80, is then treated as the app's own page. A
  proxy on the same computer as the app (not in the compose setup) also needs
  `FORWARDED_ALLOW_IPS=127.0.0.1`, or every visitor shares one count of wrong
  passwords.
- The default image carries search by meaning (928 MB on disk, 252 MB to pull),
  so it works with no network. `--build-arg WITH_EMBEDDER=0` leaves it out (597
  MB on disk, 138 MB to pull): search by keyword and an Ollama embedder on the
  host (`OLLAMA_URL`).
- What a container cannot do: the desktop window and tray, native file dialogs,
  the Start menu shortcuts and Repair, and the "Allow other devices" switch (use
  the port mapping instead).
- Built and run on 2026-12-22 with no network: the image runs as `mm`, answers
  `/` and `/health` on port 8000, writes to `/data` and finds a note by meaning;
  `tests/test_docker_files.py` reads the files as text.

## Running it

```bash
python -m tessellate             # a browser tab at http://localhost:8000
python -m tessellate --desktop   # the same app in its own window
```

Without `pywebview`, `--desktop` falls back to a browser tab rather than
failing.

**A name instead of localhost.** In Settings, Account & security, Address
names, type a short name (or set `TESSELLATE_LOCAL_NAME=tessellate`, which
wins) and
the launcher, window and tray open `http://tessellate.localhost:8000`.
Browsers resolve every `*.localhost` name to this computer themselves, so it
needs no DNS, hosts file or admin rights. The rebinding guard accepts that one
name, and only from this computer itself; any other `*.localhost` name, or the
same name arriving from the network, is refused.
A new name is a new origin: sign in once, and per-browser settings (theme,
panel widths) start from their defaults. Other devices keep the
`https://<computer>.local:<port>` address Settings shows. A public domain
needs a reverse proxy with TLS (the proxy gets the certificate; the app does
not): list its name under Address names (adding one asks for your password)
or in `TESSELLATE_ALLOWED_HOSTS` (Docker section above).

On first run you choose a password and type it twice (bcrypt-hashed, kept on your machine). Then
add a model: see [MODELS.md](MODELS.md).

Other commands:

| Command | What it does |
| --- | --- |
| `python -m tessellate --export PATH` | Write your notes to PATH as a Markdown zip, then exit. Private notes go in without their text (no password is asked); `--leave-private` leaves them out |
| `python -m tessellate --reset-password` | Clear a forgotten password so you can set a new one; private notes stay sealed (the lock screen's "Forgot your password?" does the same, or keeps them with a recovery key) |
| `python -m tessellate --reinstall` | One-click repair: clears the app window's cached profile, then starts normally; what the installer's Repair shortcut runs, and your notes and settings are never touched |
| `python -m tessellate --capture` | Open the quick capture window on the running app: bind it to a key in your system settings |
| `python -m tessellate.mcp_server` | A stdio MCP server for another program on this computer: the app's non-destructive tools, your notes as readable resources (`memorymap://note/<id>`, never a private note) and your skills as prompts. The program must pass this notebook's `TESSELLATE_MCP_TOKEN` (Settings shows it in the snippet to copy), and it can only read until "Let that app add and change notes" is on |
| `Tessellate --mcp` | The same server from the packaged app, which has no Python to run the line above with (live behaviour of the windowed exe: needs device) |

### Environment variables

Set these in your environment, or in `.env` in the project folder for a source
install.

| Variable | Default | What it does |
| --- | --- | --- |
| `TESSELLATE_DATA_DIR` | `data` beside a source checkout; the per-user app folder when installed | Where your notes, preferences, uploads and backups live |
| `TESSELLATE_PORT` | `8000` | The port the server listens on (`--port` sets it for you) |
| `TESSELLATE_LAN_PORT` | `8443` | The HTTPS port other devices use, when Settings, Account & security allows them |
| `OLLAMA_URL` | `http://localhost:11434` | Where Ollama listens |
| `TESSELLATE_SEARXNG_PORT` | `8888` | The port for the SearXNG instance the app can run for web search |
| `TESSELLATE_NO_AUTO_INSTALL` | unset | Set it to stop the search model's download for good, whatever the answer to the one-time question |
| `TESSELLATE_EMBED_THREADS` | automatic | How many threads the built-in search model may use |
| `TESSELLATE_RAM_GB` | detected | Overrides the memory the app thinks it has, for a container |
| `TESSELLATE_EXTRAS_MIRROR` | unset | A mirror for the pinned downloads in Settings, Packages |
| `TESSELLATE_CAPTIONS_URL` | unset | A live-captions helper of your own (one that speaks whisper.cpp's `whisper-server` dialect, on this computer); when set, the app never starts its own |

A model backend other than Ollama is chosen in **Settings, Models**, not here.

## Updating

Nothing about updating touches the network until you say so.

- **The installed app** is a snapshot. The first start asks once whether to
  check for updates automatically, and until you answer nothing about updating
  touches the network. Settings, About, Updates holds the answer as **Check
  GitHub for a newer version** (off until you say yes, like web search), and
  with it on a bar at the top tells you when a newer release exists (close
  it to hide it for that version; **Show the update bar** turns it off). The
  **Check for updates** button checks once even with the switch off. On a
  packaged Windows install, the bar's **Update** button runs the official
  installer for you; nothing is downloaded or installed until you press it.
  Before it runs, the app checks that the release signed that file as that
  version, and that it is newer than the one you have. To go back, **Choose a
  specific version** in Settings, About lists the recent releases with the older
  ones marked; the one you pick must be signed as that version. A release that
  cannot open the notebook as your version keeps it (0.8.0 and before) is not
  installed, and the app says so.
  Elsewhere it opens the release page.
- **A launcher copy** asks once, the first time it starts, whether to check for
  updates. Answer yes and the update bar tells you when a release exists. It
  pulls the latest code from GitHub at launch (then reinstalls dependencies
  when `requirements.txt` changes) only if you turn on **Pull the latest code
  when start.sh or start.bat runs**. Answer no and it runs what is here.
  Settings, About, Updates can change the answer
  and choose between finished releases and the newest changes. `--no-update`
  skips the step for one launch.

Schema upgrades happen on their own at startup: new columns are added in
place, and your notes are not touched. You never need to delete
`memorymap.db` to update.

### From an install made before the rename

The app was renamed, and the installer, the program folder and the downloads
are renamed with it, so the new installer does not update the old one in place.

1. **Save your notes first.** Copy your data folder somewhere safe:
   `%APPDATA%\MemoryMap AI` (older installs) or `%APPDATA%\Tessellate`.
   Press `Win + R`, paste the path and press Enter. A backup from Settings
   also works.
2. Uninstall the old version. If a folder is left behind, delete it:
   `C:\Program Files\MemoryMap AI` (the program only, not your notes).
3. Download the latest installer from the
   [releases page](https://github.com/Braydenh563/Tessellate/releases/latest)
   and install it.

Your notes live in the data folder, not in Program Files, so the new version
finds them. If it does not, close it and copy your saved folder back to
`%APPDATA%\Tessellate`.

## Uninstalling

**The Windows installer:** Windows Settings, Apps, Tessellate, Uninstall. That
removes the program and its Start Menu entries and leaves your notes and
settings in `%APPDATA%\Tessellate` (or `%APPDATA%\MemoryMap AI`). It then asks whether to delete the
optional packages you downloaded (the `python-extras` and `extras` folders,
which can be large); a silent uninstall keeps them. To take your notes with you first, use
Settings, Import & export.

**A source checkout:** run `./uninstall.sh` (or `uninstall.bat`). It removes the
virtual environment the launcher built and its caches, and leaves your notes
alone unless you pass `--delete-data`. Start with `--dry-run`: it lists
everything that would go, with a size against each, and changes nothing.

| Flag | What it does |
| --- | --- |
| `--dry-run` | List what would be removed, with sizes, and change nothing |
| `--export PATH` | Write your notes to PATH as a Markdown zip first |
| `--delete-data` | Also delete your notes and `.env`, asked for separately |
| `--shortcuts` | Also remove the desktop shortcut `--shortcut` created |
| `--yes` | Skip the "remove the virtual environment?" prompts |
| `--help` | Show the list and exit |

It stops rather than delete under a Tessellate that is still running, so close
the app first. `--delete-data` asks you to type DELETE at its own prompt,
which `--yes` does not skip.

`--export` writes the same Markdown zip as Settings, Import & export: one `.md`
file per note, with its metadata in the frontmatter. For a copy you can restore
into the app, use Settings, Import & export, Export full backup instead.

The optional packages can be installed, reinstalled or removed one at a time,
without a terminal, from **Settings, Packages**.
