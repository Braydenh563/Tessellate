@echo off
title Tessellate
REM ===================================================================
REM  Tessellate - one-click launcher for Windows
REM
REM  Double-click this file, or run "start.bat" in a terminal. It sets
REM  everything up the first time, then just runs the app after that:
REM
REM    1. use the app's own .venv Python (only needs a system Python the
REM       very first time, to build that .venv)
REM    2. install / update dependencies + the app itself
REM    3. copy .env.example to .env the first time
REM    4. start the server and open your browser at localhost:8000
REM
REM  Flags: see "start.bat --help". start.sh takes the same set in the
REM  same order, on purpose - one launcher contract on both platforms, so
REM  a support answer "run start --doctor" is the same sentence whoever is
REM  asking. tests\test_launcher_scripts.py fails the build if the two
REM  help texts ever drift apart.
REM
REM  Editors beware. Each of these is a failure this file has already had:
REM
REM    * never put ( or ) inside an ECHO that sits within an IF ( ... )
REM      block - cmd reads the ) as the end of the block and the script
REM      dies. Keep echoed text paren-free. The doctor rows and the help
REM      text below are written paren-free for this reason alone. Parens
REM      inside a DOUBLE-QUOTED argument are counted correctly and are
REM      safe, which is why the Python one-liners below can have them.
REM    * %1 inside a parenthesized block is expanded when the block is
REM      PARSED, so a SHIFT earlier in the same block does not move it.
REM      The flag parser below reads %~2 before it shifts, never after.
REM    * every SET in cmd.exe makes a real environment variable that the
REM      child processes inherit, so a name that collides with something
REM      pip or git reads is a live hazard - see the long MM_PIP_LOG note
REM      in step 2.
REM    * ECHO of a delayed-expansion variable puts the redirect FIRST,
REM      >>"file" echo !VAR!, because a value ending in a digit turns
REM      "echo !VAR!>>file" into a numbered stream redirect instead.
REM ===================================================================

REM  The two lines that read this script's own path run FIRST, with delayed
REM  expansion off. %~dp0 and %~f0 are expanded when the line is parsed, and
REM  with delayed expansion on, cmd then scans the result for "!" again: a
REM  folder called "Notes!" or "Hi!there" lost the "!" (and anything between
REM  two of them), so MM_HOME, MM_SELF and the cd below named a folder that
REM  does not exist. The SETLOCAL below nests inside this one; every
REM  ENDLOCAL in the script is followed by an exit, so the extra level costs
REM  nothing (cmd closes it when the script ends).
setlocal disabledelayedexpansion
cd /d "%~dp0"

REM  This script's own path, captured before the argument parser below runs.
REM  SHIFT moves %0 along with the rest, so after `start-desktop.bat` had
REM  passed --desktop, "%~f0" further down expanded to
REM  "C:\...\MemoryMap-AI\--desktop" and the self-update relaunch failed with
REM  "is not recognized as an internal or external command". Reported
REM  exactly that way. Nothing after :parse_args may use %~f0 or %~dp0
REM  (tests\test_launcher_scripts.py holds that line).
set "MM_HOME=%~dp0"
set "MM_SELF=%~f0"

setlocal enabledelayedexpansion

REM Generate the ESC character to allow ANSI color codes in Windows CMD
for /F %%a in ('echo prompt $E ^| cmd') do set "ESC=%%a"

REM  The arguments this run was given, captured before the parser below
REM  starts shifting them away: SHIFT does not rewrite %*, so this is the
REM  one chance to keep them for the self-update relaunch further down.
REM  Without it every flag was silently dropped by that relaunch, a bug
REM  that only ever showed on a machine with an update waiting.
set "MM_ARGS=%*"

REM --- Where the data actually is --------------------------------------
REM  The same precedence the app itself uses, see core\config.py: an
REM  explicit TESSELLATE_DATA_DIR in the environment, else one set in .env,
REM  else the "data" folder beside this script. Resolved this early because
REM  three separate things below need it before any Python exists to be
REM  asked: the launcher log, the doctor's disk and size rows, and the line
REM  that tells someone where their notes actually are.
set "MM_DATA_DIR=%TESSELLATE_DATA_DIR%"
if not defined MM_DATA_DIR set "MM_DATA_DIR=%MEMORYMAP_DATA_DIR%"  & REM brand: keep (the name before the rename)
if not defined MM_DATA_DIR if exist ".env" (
  for /f "tokens=1,* delims==" %%A in ('findstr /B /C:"TESSELLATE_DATA_DIR=" ".env" 2^>nul') do set "MM_DATA_DIR=%%B"
  if not defined MM_DATA_DIR for /f "tokens=1,* delims==" %%A in ('findstr /B /C:"MEMORYMAP_DATA_DIR=" ".env" 2^>nul') do set "MM_DATA_DIR=%%B"  & REM brand: keep
)
if not defined MM_DATA_DIR set "MM_DATA_DIR=data"
REM  Unquoted SET on purpose: the replacement removes double quotes, and a
REM  bare " inside set "VAR=..." ends the quoting early and takes the rest
REM  of the line with it.
set MM_DATA_DIR=!MM_DATA_DIR:"=!

REM --- Flags -----------------------------------------------------------
REM  Parsed before anything touches the network, the venv or the screen, so
REM  --help, --version and --doctor are always instant and always work,
REM  including on a machine where the install is broken - which is exactly
REM  the machine someone runs --doctor on.
REM
REM  Both forms of the desktop flag are accepted: the bare word "desktop"
REM  is what start-desktop.bat has always passed, and --desktop is what
REM  anyone who has read --help will type.
set "MM_PORT=%TESSELLATE_PORT%"
if not defined MM_PORT set "MM_PORT=8000"
set "MM_NO_BROWSER=0"
set "MM_NO_UPDATE=0"
set "MM_REINSTALL=0"
set "MM_ACTION="
set "MM_BAD_FLAG="
set "MM_RESTART_ARG="
set "MM_RESTART_PID="

:parse_args
if "%~1"=="" goto :parse_done
set "MM_ARG=%~1"
if /i "%~1"=="desktop" (
  set "MM_DESKTOP=1"
  shift
  goto :parse_args
)
if /i "%~1"=="--desktop" (
  set "MM_DESKTOP=1"
  shift
  goto :parse_args
)
if /i "%~1"=="--port" (
  REM  %~2 is read here, before either SHIFT runs: see the header note.
  set "MM_PORT=%~2"
  shift
  shift
  goto :parse_args
)
if /i "!MM_ARG:~0,7!"=="--port=" (
  set "MM_PORT=!MM_ARG:~7!"
  shift
  goto :parse_args
)
if /i "%~1"=="--no-browser" (
  set "MM_NO_BROWSER=1"
  shift
  goto :parse_args
)
if /i "%~1"=="--no-update" (
  set "MM_NO_UPDATE=1"
  shift
  goto :parse_args
)
if /i "%~1"=="--reinstall" (
  set "MM_REINSTALL=1"
  shift
  goto :parse_args
)
if /i "%~1"=="--doctor" (
  set "MM_ACTION=doctor"
  shift
  goto :parse_args
)
if /i "%~1"=="--logs" (
  set "MM_ACTION=logs"
  shift
  goto :parse_args
)
if /i "%~1"=="--shortcut" (
  set "MM_ACTION=shortcut"
  shift
  goto :parse_args
)
if /i "%~1"=="--version" (
  set "MM_ACTION=version"
  shift
  goto :parse_args
)
if /i "%~1"=="-V" (
  set "MM_ACTION=version"
  shift
  goto :parse_args
)
if /i "%~1"=="--help" (
  set "MM_ACTION=help"
  shift
  goto :parse_args
)
if /i "%~1"=="-h" (
  set "MM_ACTION=help"
  shift
  goto :parse_args
)
REM  Internal: Settings' Restart passes the pid of the copy it replaces, and the
REM  app waits for it to go (restart_app in __main__.py). Restart now goes
REM  through this script like any other start, so it repairs and updates too.
if /i "%~1"=="--restart-after" (
  set "MM_RESTART_ARG=--restart-after %~2"
  set "MM_RESTART_PID=%~2"
  REM  The open page waits for the new copy and reloads itself: no second tab.
  set "MM_NO_BROWSER=1"
  shift
  shift
  goto :parse_args
)
set "MM_BAD_FLAG=%~1"
shift
goto :parse_args
:parse_done

REM  An unknown flag is a typo, and a typo that silently starts the app
REM  anyway is how someone spends ten minutes wondering why --no-browsr
REM  still opened a browser. Exit 2, not 1: 1 already means "the app tried
REM  and failed", and a script wrapping this one needs to tell those apart.
if defined MM_BAD_FLAG (
  echo Unknown option: !MM_BAD_FLAG!
  echo.
  call :help
  endlocal
  exit /b 2
)

REM  Validated with cmd's own tools, because this runs before any Python is
REM  guaranteed to exist. A FOR /F whose delims are the ten digits yields no
REM  token at all for an all-digit string and one token for anything else,
REM  which is the whole numeric test in one line. The length check comes
REM  first because a twelve-digit "port" would overflow the 32-bit
REM  arithmetic IF uses for LSS and GTR.
set "MM_PORT_BAD="
if not defined MM_PORT set "MM_PORT_BAD=1"
if not defined MM_PORT_BAD if not "!MM_PORT:~5!"=="" set "MM_PORT_BAD=1"
if not defined MM_PORT_BAD for /f "delims=0123456789" %%C in ("!MM_PORT!") do set "MM_PORT_BAD=1"
if not defined MM_PORT_BAD if !MM_PORT! LSS 1 set "MM_PORT_BAD=1"
if not defined MM_PORT_BAD if !MM_PORT! GTR 65535 set "MM_PORT_BAD=1"
if defined MM_PORT_BAD (
  echo --port needs a number between 1 and 65535, not !MM_PORT!
  echo.
  call :help
  endlocal
  exit /b 2
)

REM  Set rather than passed on the command line: it has to survive the
REM  relaunch below AND reach "python -m tessellate", which reads it in
REM  __main__.py. One variable, two readers, no argument plumbing.
set "TESSELLATE_PORT=!MM_PORT!"
set "MM_URL=http://localhost:!MM_PORT!"
REM  TESSELLATE_LOCAL_NAME=tessellate opens http://tessellate.localhost:PORT
REM  instead: browsers resolve any *.localhost to this computer themselves, so
REM  the name needs no DNS, hosts file or admin rights. A new name is a new
REM  origin, so sign-in and per-browser settings start fresh once.
if defined TESSELLATE_LOCAL_NAME (
  echo !TESSELLATE_LOCAL_NAME!| findstr /r /x "[a-z0-9-][a-z0-9-]*" >nul 2>&1
  if errorlevel 1 (
    echo TESSELLATE_LOCAL_NAME takes letters, digits and hyphens; using localhost.
  ) else (
    set "MM_URL=http://!TESSELLATE_LOCAL_NAME!.localhost:!MM_PORT!"
  )
)

if /i "!MM_ACTION!"=="help" (
  call :help
  endlocal
  exit /b 0
)
if /i "!MM_ACTION!"=="version" goto :do_version
goto :after_version
:do_version
call :read_version MM_VERSION
set MM_VERSION=!MM_VERSION:"=!
if not defined MM_VERSION set "MM_VERSION=unknown"
echo Tessellate !MM_VERSION!
echo Installed at: !CD!
echo Your notes:   !MM_DATA_DIR!
endlocal
exit /b 0
:after_version

REM --- The launcher log ------------------------------------------------
REM  Asked for as part of one launcher contract: every run leaves a file, so
REM  "it did not start" can be answered by reading something rather than by
REM  asking someone to reproduce it with a terminal open. Same path on both
REM  platforms, <data>\logs\launcher-<date>.log, so the doctor row and the
REM  --logs flag below can both find it without being told.
REM
REM  cmd has no tee, so this is not a copy of the console: the phase
REM  headlines, the failures, and git's and pip's own output are appended
REM  here as they happen, which is the part that answers "what stopped".
REM
REM  %DATE% is locale-formatted and can carry a weekday prefix, so the
REM  separators are normalised and the last ten characters taken: that is
REM  one file per day whatever the regional order turns out to be. Nothing
REM  reads the date back out of the name - the doctor picks the newest log
REM  by modification time - so the order of the fields does not matter.
set "MM_LOG_DIR=!MM_DATA_DIR!\logs"
set "MM_LOG="
if not exist "!MM_LOG_DIR!" mkdir "!MM_LOG_DIR!" >nul 2>nul
if exist "!MM_LOG_DIR!" (
  set "MM_LOG_DATE=%DATE%"
  set "MM_LOG_DATE=!MM_LOG_DATE:/=-!"
  set "MM_LOG_DATE=!MM_LOG_DATE:.=-!"
  set "MM_LOG_DATE=!MM_LOG_DATE: =-!"
  set "MM_LOG_DATE=!MM_LOG_DATE:~-10!"
  set "MM_LOG=!MM_LOG_DIR!\launcher-!MM_LOG_DATE!.log"
)
REM  Written straight rather than through :log because MM_ARGS is whatever
REM  the user typed: delayed expansion is not re-parsed, so an ampersand in
REM  it lands in the file instead of splitting this line into two commands.
if defined MM_LOG >>"!MM_LOG!" echo(--- %DATE% %TIME% start.bat !MM_ARGS! ---
REM  Ten days of launches is plenty to answer "what changed since it last
REM  worked", and this folder is inside the user's notebook - it must never
REM  be the thing that fills a disk.
if defined MM_LOG (
  for /f "skip=10 delims=" %%F in ('dir /b /o-d "!MM_LOG_DIR!\launcher-*.log" 2^>nul') do del /q "!MM_LOG_DIR!\%%F" >nul 2>nul
)

REM --- The status protocol ---------------------------------------------
REM  step, total, title, detail and state separated by vertical bars, one
REM  line per transition, appended so the file is a history rather than a
REM  single current value: a window that opens late - the Python loading
REM  window, handed the same file - can then render every step that already
REM  happened with a tick beside it, instead of showing an empty list and
REM  only learning about the steps still to come. See scripts\splash.ps1
REM  for the Windows renderer and src\tessellate\core\launch_status.py for
REM  the parser both Python surfaces share. state is active, done or failed.
set "MM_STEP_UPDATE=1"
set "MM_STEP_PYTHON=2"
set "MM_STEP_DEPS=3"
if defined MM_DESKTOP (
  set "MM_STEP_WINDOW=4"
  set "MM_STEP_START=5"
  set "MM_STEP_TOTAL=5"
) else (
  set "MM_STEP_WINDOW=0"
  set "MM_STEP_START=4"
  set "MM_STEP_TOTAL=4"
)

REM --- Launch splash ---------------------------------------------------
REM  Everything below this line - the git pull, building .venv, and a pip
REM  install that can run to several hundred megabytes - happens before
REM  Python exists, so before __main__.py can show its own loading window.
REM  Reported directly: those pre-processes "take a while to actually open
REM  the window so the user doesn't think the application didn't start
REM  properly because they didn't have access to the terminal logs".
REM
REM  So a splash goes up first, within a second of the double-click, and
REM  the phases below write the protocol above into MM_SPLASH_FILE for it
REM  to display. Deleting the file closes the window.
REM
REM  Entirely best-effort: launched detached, errorlevel never checked, and
REM  every path out of this script deletes the file. A machine with no
REM  PowerShell, a locked-down execution policy or no desktop session just
REM  does not get a splash, exactly as before.
REM
REM  Not shown for --doctor, --logs, --shortcut or --version: those print a
REM  table or a path and exit, and a borderless window over the top of a
REM  console someone is deliberately reading is noise.
REM
REM  MM_CHILD guards it the same way it guards the self-update: the child
REM  process inherits MM_SPLASH_FILE and keeps writing to the splash the
REM  parent already opened, instead of opening a second one on top of it.
if not defined MM_CHILD if "!MM_ACTION!"=="" (
  set "MM_SPLASH_FILE=%TEMP%\mm_splash_%RANDOM%.txt"
  REM  -IconPath so the splash window and its taskbar button carry the app's
  REM  icon rather than PowerShell's. splash.ps1 works this out for itself
  REM  from its own location too; passing it explicitly means the packaged
  REM  layout, where scripts\ and frontend\ may not be siblings, does not
  REM  have to match the checkout's.
  REM  -LogPath so Details can show the tail of this run's log and the error
  REM  card can offer to open it; -LauncherPath so Try again re-runs this
  REM  exact script; -DataDir for the tip that answers "where are my notes".
  REM  All three are optional on the splash's side: it degrades to saying so.
  REM  -WindowStyle Hidden hides the console this script shares with it, so it is
  REM  passed only when Settings says to hide the console. The dot stands for a quote.
  set "MM_HIDE_CONSOLE="
  if defined MM_DESKTOP findstr /R /C:"show_console_on_startup.: *false" "!MM_DATA_DIR!\preferences.json" >nul 2>nul && set "MM_HIDE_CONSOLE=-WindowStyle Hidden"
  if exist "scripts\splash.ps1" start "" /b powershell -NoProfile -ExecutionPolicy Bypass !MM_HIDE_CONSOLE! -File "scripts\splash.ps1" -StatusFile "!MM_SPLASH_FILE!" -IconPath "!MM_HOME!frontend\icon.ico" -LogPath "!MM_LOG!" -LauncherPath "!MM_SELF!" -DataDir "!MM_DATA_DIR!" >nul 2>nul
)
REM  The seed line, so the splash has a step list to draw the moment it
REM  opens rather than an empty panel for the first second.
REM
REM  **Not in the relaunched child, and that is the "3 of 5" report.** After
REM  the update step finishes, this script re-invokes itself with MM_CHILD set
REM  (see the update block below) so the new code runs rather than the code
REM  that was on disk when the launch started. The child re-runs this line,
REM  and `launch_status.summarise` keeps the *last* state written for each
REM  step: so the parent's "Update ... done" was overwritten with "Getting
REM  ready ... active", and the child then jumps straight past the update
REM  block without ever writing a done for it again. The screenshot in the
REM  report shows exactly that, Update sitting on "Getting ready" with a blue
REM  dot while Python, Dependencies and Desktop window are all ticked: three
REM  of five, on a launch where the update had already succeeded.
REM
REM  The child inherits the parent's status file and the parent already put a
REM  real answer in it, so there is nothing to seed.
if not defined MM_CHILD if "!MM_ACTION!"=="" call :status !MM_STEP_UPDATE! "Update" "Getting ready" "active"

if /i "!MM_ACTION!"=="doctor" goto :do_doctor
if /i "!MM_ACTION!"=="logs" goto :do_logs
if /i "!MM_ACTION!"=="shortcut" goto :do_shortcut

REM --- Preflight --------------------------------------------------------
REM  The three commonest ways a launch dies, checked in the second before it
REM  starts rather than left to surface as a traceback four minutes in. A
REM  subset of --doctor on purpose: the rest of that table costs network
REM  round trips, and nobody wants to wait for an Ollama probe to open their
REM  notebook.
REM  A restart waits for the copy it replaces to be gone first: while that one
REM  still answered, the port check below read it as already running, opened it
REM  and exited, and then nothing was left running.
if defined MM_RESTART_PID call :wait_for_old_copy
call :port_check
set "MM_PORT_CANCELLED="
if defined MM_PORT_STUCK call :port_stop_stuck
if defined MM_PORT_CANCELLED goto :cancelled
if defined MM_PORT_MINE goto :already_running
if defined MM_PORT_BUSY call :port_next_free
if defined MM_PORT_BUSY (
  set "MM_FAIL_MSG=Port !MM_PORT! and the next 20 are in use by other programs."
  set "MM_FAIL_FIX=Close one, or start on another port: start.bat --port 9000"
  goto :fail
)

REM  Asked once, not again by the relaunch after an update.
if defined MM_CHILD goto :preflight_disk_done
REM  Disk is only checked once there is a Python to ask. cmd's own way of
REM  reading free space is DIR's English "bytes free" footer, which is the
REM  wrong thing to fail a launch on: on a localised Windows it would read
REM  as "no space" and stop a launch that was fine.
if not exist ".venv\Scripts\python.exe" goto :preflight_disk_done
set "MM_FREE_MB="
for /f "delims=" %%F in ('".venv\Scripts\python.exe" -c "import shutil,sys;print(shutil.disk_usage(sys.argv[1]).free//1048576)" "!MM_DATA_DIR!" 2^>nul') do set "MM_FREE_MB=%%F"
if not defined MM_FREE_MB goto :preflight_disk_done
if !MM_FREE_MB! GEQ 200 goto :preflight_disk_done
set "MM_FAIL_MSG=Less than 200 MB free on the drive holding your notes."
set "MM_FAIL_FIX=Free some space and run this again. start.bat --doctor shows the exact figure."
goto :fail
:preflight_disk_done

REM  --reinstall is the one-line answer to every "delete .venv and try
REM  again" support reply this project has ever sent. Done here, before the
REM  venv check below, so the rebuild is the ordinary first-run path rather
REM  than a second code path that can rot.
REM  Settings, About, Maintenance's "Reinstall on next start" leaves this
REM  file (core/maintenance.py REINSTALL_MARKER): the app cannot rebuild the
REM  environment it is running from. It counts as --reinstall once.
if exist "!MM_DATA_DIR!\reinstall-on-next-start" (
  set "MM_REINSTALL=1"
  del /q "!MM_DATA_DIR!\reinstall-on-next-start" >nul 2>nul
  call :log "reinstall-on-next-start found, rebuilding .venv"
)
if "!MM_REINSTALL!"=="1" if exist ".venv" (
  echo  !ESC![1;38;5;73m[..]!ESC![0m Removing .venv to rebuild it from scratch...
  call :log "removing .venv for --reinstall"
  rmdir /s /q ".venv" >nul 2>nul
)

REM --- What Settings says about updating -------------------------------
REM  **The launcher obeys the app's own update settings** (INBOX 221, the
REM  owner: "make sure all the auto update whether upon new release or
REM  following main works which can be adjusted and set in settings and make
REM  sure the bat and sh files stick to the set things in those settings").
REM
REM  Before this, the block below ran `git pull --ff-only` on every launch of
REM  a git checkout whatever Settings -> About said, so both switches there
REM  were half true: "Update automatically" turned off still updated the code
REM  on the next launch, and "Stable (tagged releases)" still followed
REM  whatever branch was checked out.
REM
REM  Read straight out of preferences.json with findstr, the same way
REM  start.sh reads it with sed, and for the same reason: this runs before
REM  .venv exists on a first launch, so there is no Python to ask. The app
REM  writes that file with indent=2 (core\atomic_io.py), one key per line, so
REM  a key and its value on the same line is the whole of the parse.
REM
REM  **"ask" until the person has answered** (the owner, 2026-10-05, "Ask
REM  once", WORLD_CLASS_PLAN 12): read in :read_update_plan, which the
REM  doctor calls too, so its row and this step never disagree.
call :read_update_plan

REM --- 0. Self-update, then re-launch a FRESH copy --------------------
REM  A running .bat is read from disk by byte offset, so a git pull that
REM  rewrites this file mid-run would corrupt it. To stay safe we pull,
REM  then re-launch the (possibly updated) script in a child process and
REM  stop this one. The MM_CHILD guard prevents an endless loop.
REM
REM  `http.lowSpeedLimit`/`http.lowSpeedTime` are git's own "abort a
REM  connection that has gone quiet" option - the same flags start.sh
REM  uses, and the same ones that turned a black-holed connection (a
REM  listener that accepts and never answers) into a five-second failure
REM  instead of a long stall when tested against one. They don't bound the
REM  very first connect, so a proxy that never completes even a handshake
REM  still falls back to git's own much longer default - rare next to "no
REM  internet" or "a slow/stalled proxy", which is what these are for.
REM
REM  Output is captured to a temp file rather than left to print live, so
REM  a failure can be told apart from a real internet connection - but the
REM  same file is shown either way (see below), so nothing that used to
REM  print here goes missing.
REM
REM  Written flat rather than as one nested IF block: every ECHO below would
REM  otherwise sit inside parentheses, which is the trap the header names,
REM  and the flags now make the entry conditions three questions rather
REM  than one.
if defined MM_CHILD goto :after_update
if "!MM_NO_UPDATE!"=="1" goto :no_update
if "!MM_UPDATE_PLAN!"=="off" goto :updates_off
if "!MM_UPDATE_PLAN!"=="ask" goto :updates_ask
REM  **A skipped step is still a step, and these two jumps are the whole of
REM  the "only loads up to step 3/5 and then it loads" report.** The splash's
REM  bar is a count of steps that reached `done` over the total
REM  (`launch_status.percent`, and it counts `done` on purpose so the bar
REM  cannot claim 100% while the last and longest phase is running). Both
REM  lines below leave before anything is written for step 1, so on a machine
REM  with no git, or an install that is a downloaded copy rather than a
REM  checkout, the history holds steps 2, 3 and 4 done with 5 active: three of
REM  five, for ever, and then the app opens. Nothing was wrong with the launch;
REM  the bar was counting a step nobody had told it about.
REM
REM  Ticked with the reason instead. "Skipped" is a real outcome for this step
REM  and the list has always shown the others that way ("Offline, skipped",
REM  "Skipped, --no-update"); these two were the only exits that said nothing
REM  at all.
where git >nul 2>nul || (
  call :status !MM_STEP_UPDATE! "Update" "Skipped, git is not installed" "done"
  goto :after_update
)
if not exist ".git" (
  call :status !MM_STEP_UPDATE! "Update" "Skipped, not a git checkout" "done"
  goto :after_update
)
set "MM_CHILD=1"
echo  Checking for updates...
call :status !MM_STEP_UPDATE! "Update" "Checking for updates on GitHub" "active"
REM Read before the pull so a real version change can be reported to
REM the app after relaunch, the same way start.sh's own self-update
REM block does - this script's update runs and finishes before the
REM server (and browser tab) exist, so nothing else can tell "was I
REM just updated?" without this.
call :read_version MM_VERSION_BEFORE
set "MM_GIT_LOG=%TEMP%\mm_git_update_%RANDOM%.log"
REM  **Two channels, one shape.** "main" fast-forwards the branch, which is
REM  what this always did. "stable" fetches the tags and fast-forwards to the
REM  newest v* release tag instead, so a checkout on that channel moves only
REM  when a release is cut, never on an ordinary push. Both are --ff-only, so
REM  neither can rewrite or merge over local work: a checkout that has
REM  diverged is left exactly as it is and the step says so.
if "!MM_UPDATE_PLAN!"=="stable" call :pull_stable
if not "!MM_UPDATE_PLAN!"=="stable" call :pull_main
if "!MM_GIT_STATUS!"=="0" type "!MM_GIT_LOG!"
if defined MM_LOG type "!MM_GIT_LOG!" >> "!MM_LOG!" 2>nul
if "!MM_GIT_STATUS!"=="0" call :read_version MM_VERSION_AFTER
if "!MM_GIT_STATUS!"=="0" if not "!MM_VERSION_AFTER!"=="" if not "!MM_VERSION_AFTER!"=="!MM_VERSION_BEFORE!" (
  REM Picked up by routes_update.py's GET /update/source-status, purely
  REM from these two env vars - no network call on the app's own side,
  REM so this stays offline-safe like everything else update-related.
  set "MM_UPDATED_FROM=!MM_VERSION_BEFORE!"
  set "MM_UPDATED_TO=!MM_VERSION_AFTER!"
)
if "!MM_GIT_STATUS!"=="0" call :status !MM_STEP_UPDATE! "Update" "Up to date" "done"
set "MM_GIT_NET=0"
if not "!MM_GIT_STATUS!"=="0" findstr /I /C:"could not resolve" /C:"unable to access" /C:"timed out" /C:"connection refused" /C:"connection reset" /C:"network is unreachable" /C:"could not connect" /C:"bytes/sec" /C:"proxy" /C:"ssl certificate" /C:"getaddrinfo" "!MM_GIT_LOG!" >nul 2>nul
if not "!MM_GIT_STATUS!"=="0" if not errorlevel 1 set "MM_GIT_NET=1"
if not "!MM_GIT_STATUS!"=="0" if "!MM_GIT_NET!"=="1" echo         No internet - skipping update check.
if not "!MM_GIT_STATUS!"=="0" if "!MM_GIT_NET!"=="1" call :status !MM_STEP_UPDATE! "Update" "Offline, skipped" "done"
if not "!MM_GIT_STATUS!"=="0" if "!MM_GIT_NET!"=="0" echo  !ESC![1;31m[X]!ESC![0m Update failed - staying on the current version:
if not "!MM_GIT_STATUS!"=="0" if "!MM_GIT_NET!"=="0" type "!MM_GIT_LOG!" 2>nul
if not "!MM_GIT_STATUS!"=="0" if "!MM_GIT_NET!"=="0" call :status !MM_STEP_UPDATE! "Update" "Skipped, staying on this version" "done"
del /q "!MM_GIT_LOG!" >nul 2>nul
call :bail_if_cancelled
if defined MM_CANCELLED goto :cancelled
REM  !MM_ARGS! rather than nothing: the child re-parses the flags this run
REM  was given, so --port, --no-browser and the rest survive the relaunch.
REM
REM  **A relaunch with nothing to relaunch carries on instead of dying.**
REM  Reported with a screenshot: "Checking for updates..." and then
REM  '""' is not recognized as an internal or external command, followed by
REM  "Tessellate has stopped." That is this line with MM_SELF empty: cmd
REM  sees `call "" ` and reports the empty program name, the script exits,
REM  and the app never starts at all. MM_SELF is captured from %~f0 at the
REM  top and nothing after :parse_args may read %~f0 again (the test holds
REM  that line), so the only repair available here is to skip the relaunch
REM  and go on launching this copy: the update has already landed on disk,
REM  and the worst case is that it takes effect on the next start rather
REM  than this one. A launcher that starts the app is better than one that
REM  is right about needing to restart and leaves the person with nothing.
if not defined MM_SELF (
  echo         Carrying on with this launch: the update will take effect next time.
  call :log "self-update relaunch skipped: MM_SELF was empty"
  goto :after_update
)
REM  git's own tidying was part of the pull, and on Windows it held the start
REM  up. It runs beside the start instead, when git says there is enough.
if "!MM_GIT_STATUS!"=="0" start "" /b /low git gc --auto --quiet >nul 2>nul
call "!MM_SELF!" !MM_ARGS!
set "MM_RC=!errorlevel!"
endlocal & exit /b %MM_RC%
:no_update
call :status !MM_STEP_UPDATE! "Update" "Skipped, --no-update" "done"
goto :after_update
:updates_ask
REM  Not answered yet, so nothing touches the network. The question is the
REM  app's, asked once in its window: this console may sit behind the
REM  splash, where a prompt would hold the launch with nobody to see it.
echo         Nothing checked for updates: the app asks once whether to.
call :status !MM_STEP_UPDATE! "Update" "Not chosen yet, nothing checked" "done"
goto :after_update
:updates_off
REM  Said out loud and ticked as a real outcome, the same way every other
REM  skipped update here is: the two silent exits above this block are what
REM  produced the "it only loads up to step 3 of 5" report.
echo         Automatic updates are off in Settings, staying on this version.
call :status !MM_STEP_UPDATE! "Update" "Off in Settings" "done"
:after_update

echo.
echo !ESC![1;38;5;73m  ______                    ____      __
echo  /_  __/__  _____________  / / /___ _/ /____
echo   / / / _ \/ ___/ ___/ _ \/ / / __ `/ __/ _ \
echo  / / /  __(__  ^|__  )  __/ / / /_/ / /_/  __/
echo /_/  \___/____/____/\___/_/_/\__,_/\__/\___/
echo          your notes, pieced together!ESC![0m
echo.

set "VENV_PY=.venv\Scripts\python.exe"

REM --- 1. Build the venv if it doesn't exist yet ----------------------
REM  Only the FIRST run needs a system Python; after that the app uses
REM  its own .venv, so a flaky PATH can't stop later launches.
if not exist "%VENV_PY%" (
  call :status !MM_STEP_PYTHON! "Python" "Building the environment" "active"
  echo  !ESC![1;38;5;73m[1/4]!ESC![0m First-time setup - looking for Python to build the environment...
  set "PYTHON="
  REM  A tested version first: `py -3` is the newest installed, tested or not.
  for %%M in (13 12 11) do if not defined PYTHON py -3.%%M --version >nul 2>nul && set "PYTHON=py -3.%%M"
  if not defined PYTHON py -3 --version >nul 2>nul && set "PYTHON=py -3"
  if not defined PYTHON (
    python --version >nul 2>nul && set "PYTHON=python"
  )
  if not defined PYTHON (
    python3 --version >nul 2>nul && set "PYTHON=python3"
  )
  if not defined PYTHON (
    call :status !MM_STEP_PYTHON! "Python" "Not found on PATH" "failed"
    set "MM_FAIL_MSG=No Python was found."
    set "MM_FAIL_FIX=Install Python 3.11, 3.12 or 3.13 from https://www.python.org/downloads/, tick Add python.exe to PATH, then run this again."
    goto :fail
  )
  REM  Caught here, not left to surface later as a confusing pip/import
  REM  failure deep into step 2 - pyproject.toml requires 3.11+, and
  REM  building a venv with an older interpreter would "succeed" and only
  REM  fail once something actually needs a 3.11-only feature.
  !PYTHON! -c "import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)" >nul 2>nul
  if errorlevel 1 (
    for /f "delims=" %%V in ('!PYTHON! --version 2^>^&1') do set "PYVER=%%V"
    call :status !MM_STEP_PYTHON! "Python" "Too old" "failed"
    set "MM_FAIL_MSG=Found !PYVER!, but Tessellate needs Python 3.11 or newer."
    set "MM_FAIL_FIX=Install a newer Python from https://www.python.org/downloads/ and run this again."
    goto :fail
  )
  echo        Using !PYTHON! to create the virtual environment...
  !PYTHON! -m venv .venv
  if errorlevel 1 (
    call :status !MM_STEP_PYTHON! "Python" "Could not create .venv" "failed"
    set "MM_FAIL_MSG=Could not create the virtual environment."
    set "MM_FAIL_FIX=Check there is disk space and that antivirus is not blocking .venv, then run start.bat --reinstall."
    goto :fail
  )
  call :status !MM_STEP_PYTHON! "Python" "Environment ready" "done"
) else (
  echo  !ESC![1;38;5;73m[1/4]!ESC![0m Using the app's virtual environment.
  call :status !MM_STEP_PYTHON! "Python" "Using the existing environment" "done"
)

REM  A venv this broken (no working interpreter at all) gets the same
REM  medicine --reinstall already gives by hand: burn it down and build a
REM  fresh one, once, with no prompt. MM_AUTO_REPAIRED is the loop guard -
REM  read by this check and by the dependency check further down too - one
REM  automatic retry per launch, ever. INBOX 253: "automatically
REM  recoverable ... with one click", not "silently stuck" and not "asks
REM  again forever".
if not exist "%VENV_PY%" (
  if defined MM_AUTO_REPAIRED (
    call :status !MM_STEP_PYTHON! "Python" "Still broken after a rebuild" "failed"
    set "MM_FAIL_MSG=The virtual environment is broken and rebuilding it did not fix it."
    set "MM_FAIL_FIX=Run start.bat --doctor to see what is wrong, or read the log below."
    goto :fail
  )
  echo  !ESC![1;33m[^^!]!ESC![0m The environment looks broken - rebuilding it automatically...
  call :log "self-repair: .venv has no working interpreter, rebuilding"
  rmdir /s /q ".venv" >nul 2>nul
  set "MM_AUTO_REPAIRED=1"
  call "!MM_SELF!" !MM_ARGS!
  set "MM_RC=!errorlevel!"
  endlocal & exit /b %MM_RC%
)
call :bail_if_cancelled
if defined MM_CANCELLED goto :cancelled

REM --- 2. Install / update dependencies -------------------------------
REM  scripts\ready.py reads what is in .venv and answers in a moment: pip
REM  runs only when something this version names is really missing or too
REM  old, whatever changed in requirements.txt or its file time. It also
REM  points .venv at this folder after a move or a rename, which needs no
REM  build and no internet. Its exit code: 1 parts missing, 4 all there once
REM  for this same list and now not, 8 the window's own packages missing. 2 is
REM  Python's own word for a file it cannot open, and counts as 1.
set "MM_NEEDS="
set "MM_NEEDS_FILE=%TEMP%\mm_needs_%RANDOM%.txt"
set "MM_READY_ARGS="
if defined MM_DESKTOP set "MM_READY_ARGS=--window"
del /q ".venv\.mm_requirements.txt" >nul 2>nul
"%VENV_PY%" "scripts\ready.py" !MM_READY_ARGS! >"!MM_NEEDS_FILE!" 2>nul
set "MM_READY=!errorlevel!"
set /p MM_NEEDS=<"!MM_NEEDS_FILE!"
del /q "!MM_NEEDS_FILE!" >nul 2>nul
if not defined MM_NEEDS set "MM_NEEDS=Installing, this can take a few minutes"
set /a "MM_NEED_PARTS=MM_READY & 3"
set /a "MM_NEED_WINDOW=MM_READY & 8"
set /a "MM_NEED_REPAIR=MM_READY & 4"
call :log "ready: !MM_READY!, !MM_NEEDS!"

REM  It was all there for this same list, so a package was removed or broken
REM  since: repaired once, with no prompt, and said if that did not help.
if not "!MM_NEED_REPAIR!"=="0" (
  if defined MM_AUTO_REPAIRED goto :still_broken
  echo  !ESC![1;33m[^^!]!ESC![0m The environment looks broken - reinstalling the dependencies automatically...
  call :log "self-repair: a package is missing, reinstalling dependencies"
  set "MM_AUTO_REPAIRED=1"
)

if not "!MM_NEED_PARTS!"=="0" (
  call :status !MM_STEP_DEPS! "Dependencies" "!MM_NEEDS!" "active"
  echo  !ESC![1;38;5;73m[2/4]!ESC![0m Installing dependencies - this can take a few minutes for heavy AI models.
  echo         This needs the internet. After it, Tessellate works offline.
  echo         pip's own progress prints below as it happens:

  REM  `--timeout 5 --retries 0` makes pip give up on a dead connection in
  REM  seconds instead of its default (a 15s socket timeout retried 5
  REM  times per package - several minutes of silence on a dead network).
  REM
  REM  `--quiet` and a full `> log 2>&1` redirect used to hide pip's own
  REM  progress entirely - reported directly ("I hate that I can't see
  REM  what's going on and why it is taking so long"), and this is a real
  REM  multi-minute install (the app's packages, and ONNX Runtime for search by meaning).
  REM  Dropping `--quiet` and only redirecting stderr lets pip's own
  REM  "Collecting X / Downloading X (NN%%)" lines print live to the
  REM  console while errors still land in the log for the network-vs-real
  REM  check below - and because nothing here is piped, `errorlevel` still
  REM  reads directly off each pip command with no extra plumbing needed.
  REM
  REM  Named MM_PIP_LOG, not PIP_LOG - every `set` in cmd.exe becomes a real
  REM  environment variable, inherited by the pip subprocess below, and pip
  REM  reads any PIP_<OPTION> env var as if it were that CLI flag. `--log`
  REM  becomes PIP_LOG, so a variable of that exact name made pip try to
  REM  write its OWN verbose log to this same path - the one cmd.exe already
  REM  has open for the `2>>` redirect below. Two writers on one handle, and
  REM  when pip's RotatingFileHandler tried to rotate it mid-install, Windows'
  REM  exclusive locking turned that into a PermissionError logged to stderr
  REM  (reported: "Successfully installed Mako-1.4.1 alembic-1.19.1" followed
  REM  by a `--- Logging error ---` traceback from `logging.handlers`). The
  REM  install itself still succeeded - only pip's own incidental debug
  REM  logging failed - but the traceback reads as a real crash.
  set "MM_PIP_LOG=%TEMP%\mm_pip_install_%RANDOM%.log"
  set "PIP_FAILED=0"
  REM  The app's own lines, as ready.py left them: the test tools are not a
  REM  start's to install. `--no-compile`: Python compiles what it imports, a
  REM  third of the files, so a first install is about half the time.
  set "MM_REQUIREMENTS=requirements.txt"
  if exist ".venv\.mm_requirements.txt" set "MM_REQUIREMENTS=.venv\.mm_requirements.txt"
  "%VENV_PY%" -m pip install -r "!MM_REQUIREMENTS!" --no-compile --prefer-binary --disable-pip-version-check --timeout 5 --retries 0 2>"!MM_PIP_LOG!"
  if errorlevel 1 set "PIP_FAILED=1"

  REM  A repair, or an install that failed, is proved by loading the whole
  REM  app. That was part of every start; any other start that cannot load
  REM  says so in its own window and is repaired by the next one.
  REM  The app itself, not `import tessellate`: that is a five-line package
  REM  and loads whatever is missing beneath it.
  set "MM_PROVE="
  if "!PIP_FAILED!"=="1" set "MM_PROVE=1"
  if not "!MM_NEED_REPAIR!"=="0" set "MM_PROVE=1"
  set "MM_LOADS=1"
  if defined MM_PROVE (
    "%VENV_PY%" -c "import tessellate.api.app" >nul 2>nul
    if errorlevel 1 set "MM_LOADS=0"
  )

  if "!PIP_FAILED!"=="1" (
    if defined MM_LOG type "!MM_PIP_LOG!" >> "!MM_LOG!" 2>nul
    set "MM_PIP_NET=0"
    findstr /I /C:"could not resolve" /C:"unable to access" /C:"timed out" /C:"connection refused" /C:"connection reset" /C:"network is unreachable" /C:"could not connect" /C:"newconnectionerror" /C:"max retries exceeded" /C:"proxy" /C:"ssl" /C:"getaddrinfo" "!MM_PIP_LOG!" >nul 2>nul
    if not errorlevel 1 set "MM_PIP_NET=1"
    if "!MM_PIP_NET!"=="1" echo  !ESC![1;33m[^^!]!ESC![0m No internet - skipping dependency update.
    if "!MM_PIP_NET!"=="0" echo  !ESC![1;33m[^^!]!ESC![0m Could not update dependencies:
    if "!MM_PIP_NET!"=="0" type "!MM_PIP_LOG!" 2>nul
    del /q "!MM_PIP_LOG!" >nul 2>nul
    if "!MM_LOADS!"=="0" (
      call :status !MM_STEP_DEPS! "Dependencies" "Could not install" "failed"
      set "MM_FAIL_MSG=Some packages Tessellate needs are missing, and getting them needs an internet connection."
      set "MM_FAIL_FIX=Connect and run this again. start.bat --doctor shows what could not be reached."
      goto :fail
    ) else (
      echo         Launching with existing installation...
      call :status !MM_STEP_DEPS! "Dependencies" "Kept the existing install" "done"
    )
  ) else (
    del /q "!MM_PIP_LOG!" >nul 2>nul
    if "!MM_LOADS!"=="0" goto :still_broken
    "%VENV_PY%" "scripts\ready.py" --installed >nul 2>nul
    call :status !MM_STEP_DEPS! "Dependencies" "Installed" "done"
  )
) else (
  echo  !ESC![1;38;5;73m[2/4]!ESC![0m Dependencies already up to date - skipping install.
  call :status !MM_STEP_DEPS! "Dependencies" "Already up to date" "done"
)
call :bail_if_cancelled
if defined MM_CANCELLED goto :cancelled

REM  pywebview is optional and only needed for the app window, so it is
REM  installed on demand rather than for everyone, and pip is started only
REM  when it is not there yet: asking pip was a second or two of every start.
if defined MM_DESKTOP (
  set "MM_WINDOW_FAILED="
  if not "!MM_NEED_WINDOW!"=="0" (
    call :status !MM_STEP_WINDOW! "Desktop window" "Adding what the window needs" "active"
    "%VENV_PY%" -m pip install --quiet --disable-pip-version-check --timeout 5 --retries 0 pywebview
    if errorlevel 1 set "MM_WINDOW_FAILED=1"
  )
  if defined MM_WINDOW_FAILED (
    echo  !ESC![1;33m[^^!]!ESC![0m pywebview would not install - offline, or a real error - opening a browser tab instead.
    call :status !MM_STEP_WINDOW! "Desktop window" "Not available, using a browser tab" "done"
    set "MM_DESKTOP="
  ) else (
    call :status !MM_STEP_WINDOW! "Desktop window" "Ready" "done"
    REM  The tray icon (Open / Quit) is what lets a hidden window be reopened
    REM  or the app be closed, so it is installed with the window. Best effort:
    REM  without it the window just closes for real on the X button.
    if not "!MM_NEED_WINDOW!"=="0" (
      "%VENV_PY%" -m pip install --quiet --disable-pip-version-check --timeout 5 --retries 0 "pystray>=0.19.5,<0.20" Pillow
      if errorlevel 1 echo  !ESC![1;33m[^^!]!ESC![0m pystray or Pillow would not install - no system tray icon this run.
    )
  )
)

REM --- 3. First-run .env ----------------------------------------------
if not exist ".env" (
  if exist ".env.example" (
    copy /y ".env.example" ".env" >nul
    echo  !ESC![1;38;5;73m[3/4]!ESC![0m Created .env from .env.example.
  )
) else (
  echo  !ESC![1;38;5;73m[3/4]!ESC![0m Configuration found.
)

REM --- 4. Launch -------------------------------------------------------
REM  The splash's handoff. In desktop mode __main__.py opens its own loading
REM  window with a real progress bar, and passes MM_SPLASH_FILE straight
REM  through to it - see _close_launch_splash there - so the two never overlap
REM  and never leave a gap. In browser mode nothing else appears, so the file
REM  is deleted below once the tab is opening.
call :bail_if_cancelled
if defined MM_CANCELLED goto :cancelled
call :status !MM_STEP_START! "Start" "Starting the app" "active"

if defined MM_DESKTOP (
  echo  !ESC![1;38;5;73m[4/4]!ESC![0m Starting Tessellate in its own window.
  echo        Close the app window to stop it.
  echo.
  REM Asked for directly: "guide the user to where the application location
  REM is and what files to run" - !CD!, not %CD%, since this line sits
  REM inside a parenthesized if/else block under enabledelayedexpansion set
  REM at the top of this script. %CD% there would resolve once at the
  REM block's own parse time rather than when this line actually runs, the
  REM same trap !ESC! already exists to avoid. Safe to print as the
  REM install location specifically because "cd /d %~dp0" at the top of
  REM this script means it is always this script's own folder.
  echo  !ESC![1;38;5;73mInstalled at:!ESC![0m !CD!
  echo  !ESC![1;38;5;73mYour notes:!ESC![0m   !MM_DATA_DIR!
  echo  !ESC![1;38;5;73mNext time:!ESC![0m    open a terminal there and run start-desktop.bat again
  echo.
  "%VENV_PY%" -m tessellate --desktop !MM_RESTART_ARG!
  REM  Exit code 42 (RELAUNCHED_HIDDEN_EXIT_CODE, __main__.py) means "User
  REM  view" handed off to a separate, console-less pythonw.exe process and
  REM  this one exited on purpose - its job here is done. Falling through to
  REM  the shared "has stopped" message and `pause` below would leave this
  REM  window sitting on a keypress prompt forever, which is exactly the
  REM  visible terminal "User view" exists to avoid - exit here instead so
  REM  it closes itself the same way a normal double-click launch would.
  if !errorlevel! equ 42 (
    endlocal
    exit /b 0
  )
) else (
  echo  !ESC![1;38;5;73m[4/4]!ESC![0m Starting Tessellate at !MM_URL!
  if "!MM_NO_BROWSER!"=="1" echo        No browser will be opened, --no-browser. Close THIS window to stop the app.
  if "!MM_NO_BROWSER!"=="0" echo        A browser tab opens in a moment. Close THIS window, or press Ctrl+C in it, to stop the app.
  echo.
  echo  !ESC![1;38;5;73mInstalled at:!ESC![0m !CD!
  echo  !ESC![1;38;5;73mYour notes:!ESC![0m   !MM_DATA_DIR!
  echo  !ESC![1;38;5;73mNext time:!ESC![0m    open a terminal there and run start.bat again
  echo.
  REM  The app's own Python opens the tab as soon as the server beside it
  REM  answers. An absolute path this script has already created and checked, so
  REM  it needs nothing on PATH (`timeout` is an external program and has been
  REM  missing in use), and the address it opens shows the app that the tab is
  REM  on this computer, whatever an ad blocker adds (core/launch_proof.py).
  REM  Not on a restart: the tab that asked for it comes back by itself.
  if "!MM_NO_BROWSER!"=="0" if not defined MM_RESTART_ARG start "" /b "%VENV_PY%" -m tessellate --open-tab "!MM_URL!"
  REM  The last step, ticked. In desktop mode this line is deliberately
  REM  absent: __main__.py's loading window inherits the same file and owns
  REM  the Start step until the server answers, so ticking it here would put
  REM  two Starts in one list. In browser mode nothing else narrates it, and
  REM  leaving it active was why the splash, the console and the log all
  REM  ended one step short of their own total, reported as a bar that "only
  REM  ever goes to 3/5 and then it loads". The launcher really has
  REM  finished: the app starts on the next line.
  call :status !MM_STEP_START! "Start" "Handed over to the app" "done"
  REM  No second window is coming in browser mode - the tab is the app - so
  REM  the splash closes here rather than being handed on.
  if defined MM_SPLASH_FILE del /q "!MM_SPLASH_FILE!" >nul 2>nul
  "%VENV_PY%" -m tessellate !MM_RESTART_ARG!
)
set "MM_APP_EXIT=!errorlevel!"

echo.
REM  The backstop. Every ordinary path already deleted this, but an error
REM  path that exits through here must not leave a borderless always-on-top
REM  window with no owner sitting on the user's desktop. splash.ps1 also
REM  gives up on its own after MaxMinutes for the case where this script is
REM  killed outright and never runs this line at all.
if defined MM_SPLASH_FILE del /q "!MM_SPLASH_FILE!" >nul 2>nul
call :log "the app has stopped"
echo  Tessellate has stopped.
REM  Closed, quit or restarted on purpose: this window has nothing left to say,
REM  and holding it left one more console on the desktop at every Restart. It
REM  waits for a key only when the app ended with an error, which is above.
if "!MM_APP_EXIT!"=="0" (
  endlocal
  exit /b 0
)
pause
endlocal
goto :eof

REM ====================================================================
REM  Everything that prints something and exits
REM ====================================================================

:already_running
REM  The commonest support message in this whole project, "it says the
REM  address is in use", turned into an answer rather than an error: the
REM  right thing to do about a Tessellate that is already running is to open
REM  it, not to report a conflict.
echo  !ESC![1;38;5;73m[ok]!ESC![0m Tessellate is already running on port !MM_PORT! - opening it.
call :log "already running on port !MM_PORT!, opened it"
if defined MM_SPLASH_FILE del /q "!MM_SPLASH_FILE!" >nul 2>nul
REM  The desktop app's double-click brings its window forward (or opens a
REM  window onto it), as __main__.py's single-instance hand-off does, rather
REM  than a browser tab beside a running desktop app (INBOX 1637).
if defined MM_DESKTOP if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" -m tessellate --desktop
  endlocal
  exit /b 0
)
if "!MM_NO_BROWSER!"=="0" (
  if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" -m tessellate --open-tab "!MM_URL!"
  ) else (
    start "" "!MM_URL!"
  )
)
endlocal
exit /b 0

:cancelled
echo  !ESC![1;33m[^^!]!ESC![0m Cancelled - stopping before the next step.
call :log "cancelled from the splash"
endlocal
exit /b 0

:still_broken
call :status !MM_STEP_DEPS! "Dependencies" "Still broken after a repair" "failed"
set "MM_FAIL_MSG=The virtual environment is broken and reinstalling the dependencies did not fix it."
set "MM_FAIL_FIX=Run start.bat --reinstall to rebuild it from scratch, or read the log below."
goto :fail

:fail
REM  Every hard stop in this script comes through here, so a failure always
REM  carries the same three things: what happened, what to try - the wording
REM  the matching --doctor row uses, so the two never contradict each other
REM  - and where the log is.
echo.
echo  !ESC![1;31m[x]!ESC![0m !MM_FAIL_MSG!
if defined MM_FAIL_FIX echo         What to try: !MM_FAIL_FIX!
if defined MM_LOG echo         Log: !MM_LOG!
echo         Checks: start.bat --doctor
call :log "FAILED: !MM_FAIL_MSG!"
if defined MM_SPLASH_FILE del /q "!MM_SPLASH_FILE!" >nul 2>nul
pause
endlocal
exit /b 1

:do_logs
if not exist "!MM_LOG_DIR!" mkdir "!MM_LOG_DIR!" >nul 2>nul
echo Launcher logs: !MM_LOG_DIR!
start "" explorer "!MM_LOG_DIR!"
endlocal
exit /b 0

:do_shortcut
REM  A real .lnk rather than a copy of this file: it carries the icon, the
REM  working directory and the --desktop argument, which a copy cannot.
REM  uninstall.bat --shortcuts removes this exact path.
REM  The paths go into PowerShell inside single quotes, where a quote is
REM  written twice: a checkout under C:\Users\O'Brien ended the string at
REM  the apostrophe and the shortcut was never made.
call :desktop_dir
REM  A shortcut made before the rename to Tessellate goes, so the Desktop
REM  holds one name for one app. brand: keep-next
if exist "!MM_DESKTOP!\MemoryMap AI.lnk" del /q "!MM_DESKTOP!\MemoryMap AI.lnk" >nul 2>nul
set "MM_LNK=!MM_DESKTOP!\Tessellate.lnk"
set "MM_PS_LNK=!MM_LNK:'=''!"
set "MM_PS_HOME=!MM_HOME:'=''!"
powershell -NoProfile -ExecutionPolicy Bypass -Command "$s=(New-Object -ComObject WScript.Shell).CreateShortcut('!MM_PS_LNK!'); $s.TargetPath='!MM_PS_HOME!start.bat'; $s.Arguments='--desktop'; $s.WorkingDirectory='!MM_PS_HOME!'; $s.IconLocation='!MM_PS_HOME!frontend\icon.ico'; $s.Description='Tessellate'; $s.Save()" >nul 2>nul
if exist "!MM_LNK!" goto :do_shortcut_ok
set "MM_FAIL_MSG=Could not create the shortcut on your Desktop."
set "MM_FAIL_FIX=Check that your Desktop folder exists and that PowerShell is allowed to run."
goto :fail
:do_shortcut_ok
echo  !ESC![1;38;5;73m[done]!ESC![0m Shortcut created: !MM_LNK!
endlocal
exit /b 0

REM  The Desktop the shell shows, asked of the shell. OneDrive's folder
REM  backup, on by default on many new PCs, moves it to
REM  %USERPROFILE%\OneDrive\Desktop, and %USERPROFILE%\Desktop is then a
REM  folder nobody looks at, or none at all: --shortcut failed with "Could
REM  not create the shortcut on your Desktop" there, or wrote one nobody saw.
REM  start.bat and uninstall.bat carry the same lines, so --shortcuts
REM  removes exactly the file --shortcut wrote.
:desktop_dir
set "MM_DESKTOP="
for /f "usebackq delims=" %%D in (`powershell -NoProfile -Command "[Environment]::GetFolderPath('Desktop')" 2^>nul`) do set "MM_DESKTOP=%%D"
if not defined MM_DESKTOP set "MM_DESKTOP=%USERPROFILE%\Desktop"
exit /b 0

REM ====================================================================
REM  The doctor
REM
REM  One row per thing that can stop a launch, each with a tick or a cross
REM  and, for a cross, one line saying what to do about it. This is the
REM  launcher's doctor and not the app's: it has to work on a machine with
REM  no Python at all, which is why cmd answers the first rows itself and
REM  only asks the venv for the things that genuinely need an interpreter.
REM
REM  [ok] and [x] rather than the tick and cross characters: the same table
REM  is printed by start.sh, and cmd.exe's default code page, 437 or 850 on
REM  most Windows installs, renders those as mojibake. One table, both
REM  platforms, means the ASCII pair wins. Same row order and the same fix
REM  wording as start.sh so the two read as one table.
REM
REM  Written as a chain of labels rather than nested IF blocks: the rows
REM  carry paths and URLs, and a label chain keeps every ECHO out of
REM  parentheses where a bracket in a path cannot end a block early.
REM ====================================================================
:do_doctor
echo !ESC![1;38;5;73mTessellate - checks!ESC![0m
echo.
set "MM_DOCTOR_FAILED="

REM  1. Python. Version AND path: "I installed Python" and "this script can
REM  find Python" are different facts, and the second is the one that matters.
set "MM_PY="
for %%M in (13 12 11) do if not defined MM_PY py -3.%%M --version >nul 2>nul && set "MM_PY=py -3.%%M"
if not defined MM_PY py -3 --version >nul 2>nul && set "MM_PY=py -3"
if not defined MM_PY (
  python --version >nul 2>nul && set "MM_PY=python"
)
if not defined MM_PY (
  python3 --version >nul 2>nul && set "MM_PY=python3"
)
if defined MM_PY goto :doctor_python_found
call :row x "Python" "not found on PATH" "Install Python 3.11, 3.12 or 3.13, then run this again."
goto :doctor_venv
:doctor_python_found
set "MM_PYVER="
set "MM_PYPATH="
for /f "delims=" %%V in ('!MM_PY! -c "import sys;print(sys.version.split()[0])" 2^>nul') do set "MM_PYVER=%%V"
for /f "delims=" %%P in ('!MM_PY! -c "import sys;print(sys.executable)" 2^>nul') do set "MM_PYPATH=%%P"
if not defined MM_PYVER set "MM_PYVER=unknown"
!MM_PY! -c "import sys;sys.exit(0 if (3,11)<=sys.version_info<(3,14) else 1)" >nul 2>nul
if errorlevel 1 goto :doctor_python_wrong
call :row ok "Python" "!MM_PYVER! at !MM_PYPATH!"
goto :doctor_venv
:doctor_python_wrong
call :row x "Python" "!MM_PYVER! at !MM_PYPATH!" "This app is tested on 3.11 to 3.13. Install one of those and run --reinstall."

REM  2. The venv, asked the only question that matters: can it import the
REM  things the server cannot start without. A .venv folder that exists and
REM  a .venv that works are not the same thing after a move, a rename or a
REM  half-finished pip. `tessellate.api.app` (not a bare `import tessellate`,
REM  which is a five-line package with no imports of its own) is the
REM  actual module start.bat's own launch line loads first, so this walks
REM  the app's real import chain - the same check step 2b above uses to
REM  decide whether to repair automatically, so the two never disagree
REM  about what "broken" means.
:doctor_venv
if exist ".venv\Scripts\python.exe" goto :doctor_venv_present
call :row warn ".venv" "not built yet" "Normal before the first run. start.bat builds it."
goto :doctor_disk
:doctor_venv_present
".venv\Scripts\python.exe" -c "import tessellate.api.app" >nul 2>nul
if errorlevel 1 goto :doctor_venv_broken
call :row ok ".venv" "the app imports cleanly"
goto :doctor_disk
:doctor_venv_broken
call :row x ".venv" "the app fails to import" "start.bat repairs this on its own now; run it, or start.bat --reinstall to rebuild from scratch."

REM  3. Free disk on the drive the notes are on, not the drive the code is
REM  on: they are often different, and the one that fills up first is the
REM  one taking uploads and embeddings. Asked of Python when there is one,
REM  because cmd's only answer is DIR's "bytes free" footer, which is
REM  English-only and would report nothing on a localised Windows.
:doctor_disk
set "MM_FREE_MB="
if not exist ".venv\Scripts\python.exe" goto :doctor_disk_unknown
for /f "delims=" %%F in ('".venv\Scripts\python.exe" -c "import shutil,sys;print(shutil.disk_usage(sys.argv[1]).free//1048576)" "!MM_DATA_DIR!" 2^>nul') do set "MM_FREE_MB=%%F"
if not defined MM_FREE_MB goto :doctor_disk_unknown
if !MM_FREE_MB! LSS 1024 goto :doctor_disk_low
call :row ok "Disk" "!MM_FREE_MB! MB free on !MM_DATA_DIR!"
goto :doctor_port
REM  TESSELLATE_DOCTOR_OFFLINE=1 (the splash's Copy diagnostics): the rows that
REM  would touch the port the app is about to bind, the git remote or the model
REM  server are not run. An environment variable rather than a flag, because
REM  the flag-order lint wants both launchers' help to list the same flags.
if "%TESSELLATE_DOCTOR_OFFLINE%"=="1" (
  call :row ok "Port !MM_PORT!" "not checked in offline diagnostics"
  goto :doctor_updates
)
:doctor_disk_low
call :row x "Disk" "!MM_FREE_MB! MB free on !MM_DATA_DIR!" "Under 1 GB. Free some space before the first install, which needs about 300 MB."
goto :doctor_port
:doctor_disk_unknown
call :row warn "Disk" "could not read free space on !MM_DATA_DIR!"

REM  4. The port. "Already running" is a success, not a failure.
:doctor_port
call :port_check
if defined MM_PORT_UNKNOWN goto :doctor_port_unknown
if defined MM_PORT_BUSY goto :doctor_port_busy
call :row ok "Port !MM_PORT!" "free"
goto :doctor_updates
:doctor_port_unknown
call :row warn "Port !MM_PORT!" "could not check, netstat is not on PATH"
goto :doctor_updates
:doctor_port_busy
if defined MM_PORT_MINE goto :doctor_port_mine
if defined MM_PORT_STUCK (
  call :row x "Port !MM_PORT!" "Tessellate is running (pid !MM_PORT_PID!) but not answering" "Start it again and press S to stop the stuck copy, or end that pid in Task Manager"
  goto :doctor_updates
)
call :row x "Port !MM_PORT!" "in use by something else" "Close that program, or start on another port: start.bat --port 8010"
goto :doctor_updates
:doctor_port_mine
call :row ok "Port !MM_PORT!" "Tessellate is already running, open !MM_URL!"

REM  5. The update path. The same low-speed flags the pull itself uses, so
REM  this row cannot be slower than the thing it describes. cmd has no
REM  wall-clock timeout to wrap it in, which start.sh does have, so those
REM  flags are the whole bound here.
:doctor_updates
call :read_update_plan
if "!MM_UPDATE_PLAN!"=="ask" goto :doctor_updates_ask
if "!MM_UPDATE_PLAN!"=="off" goto :doctor_updates_off
if not exist ".git" goto :doctor_updates_nogit
where git >nul 2>nul
if errorlevel 1 goto :doctor_updates_nobin
if "%TESSELLATE_DOCTOR_OFFLINE%"=="1" goto :doctor_updates_offline
git -c http.lowSpeedLimit=1000 -c http.lowSpeedTime=5 ls-remote --exit-code origin HEAD >nul 2>nul
if errorlevel 1 goto :doctor_updates_quiet
call :row ok "Updates" "the git remote answered"
goto :doctor_provider
:doctor_updates_offline
call :row ok "Updates" "the git remote is not asked in offline diagnostics"
goto :doctor_provider
:doctor_updates_ask
call :row ok "Updates" "not chosen yet, so nothing is checked until you answer the one-time question"
goto :doctor_provider
:doctor_updates_off
call :row ok "Updates" "off in Settings, so a launch will not change this checkout"
goto :doctor_provider
:doctor_updates_nogit
call :row warn "Updates" "not a git checkout, so start.bat cannot self-update"
goto :doctor_provider
:doctor_updates_nobin
call :row warn "Updates" "git is not installed, so start.bat cannot self-update"
goto :doctor_provider
:doctor_updates_quiet
call :row warn "Updates" "the git remote did not answer" "Offline, or behind a proxy. The app still runs: use --no-update to skip the check."

REM  6/7. The model provider. Read straight out of preferences.json rather
REM  than through the app, because this has to work when the app is exactly
REM  what will not start. JSON is not something cmd can parse, so the file
REM  needs the venv; without one this falls back to the same defaults the
REM  app itself uses rather than skipping the row.
:doctor_provider
set "MM_PROVIDER=ollama"
set "MM_LLM_URL="
if exist ".env" (
  for /f "tokens=1,* delims==" %%A in ('findstr /B /C:"OLLAMA_URL=" ".env" 2^>nul') do set "MM_LLM_URL=%%B"
)
if defined MM_LLM_URL set MM_LLM_URL=!MM_LLM_URL:"=!
if not defined MM_LLM_URL set "MM_LLM_URL=http://localhost:11434"
if not exist ".venv\Scripts\python.exe" goto :doctor_provider_probe
set "MM_BASE=-"
REM  usebackq and backticks, not the usual 'quoted' form: FOR /F ends a
REM  single-quoted command at the next apostrophe, and Python one-liners are
REM  full of them. Backticks leave the quotes alone.
for /f "usebackq tokens=1,2" %%A in (`".venv\Scripts\python.exe" -c "import json,os,sys;p=os.path.join(sys.argv[1],'preferences.json');d=json.load(open(p,encoding='utf-8')) if os.path.exists(p) else {};print(d.get('llm_provider') or 'ollama', d.get('llm_base_url') or '-')" "!MM_DATA_DIR!" 2^>nul`) do (
  set "MM_PROVIDER=%%A"
  set "MM_BASE=%%B"
)
if not "!MM_BASE!"=="-" set "MM_LLM_URL=!MM_BASE!"
:doctor_provider_probe
if /i "!MM_PROVIDER!"=="ollama" goto :doctor_ollama
call :row ok "Provider" "!MM_PROVIDER! at !MM_LLM_URL!"
goto :doctor_notes
:doctor_ollama
if "%TESSELLATE_DOCTOR_OFFLINE%"=="1" (
  call :row ok "Ollama" "not asked in offline diagnostics"
  goto :doctor_notes
)
where curl >nul 2>nul
if errorlevel 1 goto :doctor_ollama_nocurl
set "MM_MODELS="
if not exist ".venv\Scripts\python.exe" goto :doctor_ollama_nocount
for /f "usebackq delims=" %%M in (`curl -fsS --max-time 4 "!MM_LLM_URL!/api/tags" 2^>nul ^| ".venv\Scripts\python.exe" -c "import json,sys;print(len(json.load(sys.stdin).get('models',[])))" 2^>nul`) do set "MM_MODELS=%%M"
if not defined MM_MODELS goto :doctor_ollama_quiet
call :row ok "Ollama" "!MM_LLM_URL!, models installed: !MM_MODELS!"
goto :doctor_notes
:doctor_ollama_nocount
curl -fsS --max-time 4 "!MM_LLM_URL!/api/tags" >nul 2>nul
if errorlevel 1 goto :doctor_ollama_quiet
call :row ok "Ollama" "!MM_LLM_URL! answered"
goto :doctor_notes
:doctor_ollama_nocurl
call :row warn "Ollama" "cannot check !MM_LLM_URL! without curl"
goto :doctor_notes
:doctor_ollama_quiet
call :row warn "Ollama" "nothing answered at !MM_LLM_URL!" "Start Ollama, or switch provider in Settings. Notes and search work without it."

REM  8. Where the notes are, and how big. The path is the answer to more
REM  support questions than anything else in this table.
:doctor_notes
set "MM_NOTES_SIZE=size unknown until .venv is built"
if not exist ".venv\Scripts\python.exe" goto :doctor_notes_row
for /f "usebackq delims=" %%S in (`".venv\Scripts\python.exe" -c "import os,sys;p=sys.argv[1];t=sum(os.path.getsize(os.path.join(r,f)) for r,_,fs in os.walk(p) for f in fs) if os.path.isdir(p) else 0;print(str(t//1048576)+' MB')" "!MM_DATA_DIR!" 2^>nul`) do set "MM_NOTES_SIZE=%%S"
:doctor_notes_row
if not exist "!MM_DATA_DIR!" goto :doctor_notes_missing
for %%D in ("!MM_DATA_DIR!") do call :row ok "Notes" "%%~fD, !MM_NOTES_SIZE!"
goto :doctor_last
:doctor_notes_missing
call :row ok "Notes" "!MM_DATA_DIR!, not created yet"

REM  9. The last thing that went wrong, from the log this script writes. A
REM  cross here is history, not a live fault, so it is a warn: it says
REM  "this is what failed last time", which is the sentence someone needs
REM  when the failure does not reproduce while they are watching.
:doctor_last
set "MM_LAST_LOG="
for /f "delims=" %%F in ('dir /b /o-d "!MM_LOG_DIR!\launcher-*.log" 2^>nul') do (
  if not defined MM_LAST_LOG set "MM_LAST_LOG=!MM_LOG_DIR!\%%F"
)
if defined MM_LAST_LOG goto :doctor_last_read
call :row ok "Last run" "no launcher log yet"
goto :doctor_done
:doctor_last_read
REM  SET /P from a file, not a FOR /F over findstr's output. The line comes
REM  out of a log that carries git's and pip's own text verbatim, and
REM  `set "VAR=%%E"` on a line containing a double quote and an ampersand
REM  ends the SET early and runs the rest as a command. SET /P assigns the
REM  line with no parsing at all, which is the only cmd construct that
REM  does. It reads the FIRST match rather than the last, which is usually
REM  the cause rather than the cascade; the row names the log either way.
set "MM_LAST_ERR="
set "MM_ERR_TMP=%TEMP%\mm_lasterr_%RANDOM%.txt"
findstr /I /C:"FAILED" /C:"error" /C:"traceback" "!MM_LAST_LOG!" > "!MM_ERR_TMP!" 2>nul
set /p MM_LAST_ERR=<"!MM_ERR_TMP!"
del /q "!MM_ERR_TMP!" >nul 2>nul
if not defined MM_LAST_ERR goto :doctor_last_clean
REM  Unquoted SET, so the replacement can remove the double quotes: they are
REM  the one character that could still shift CALL :row's argument
REM  boundaries below. Delayed-expanded text is never re-scanned for
REM  operators, so an ampersand in the line is already harmless here.
set MM_LAST_ERR=!MM_LAST_ERR:"=!
set "MM_LAST_ERR=!MM_LAST_ERR:~0,100!"
call :row warn "Last run" "!MM_LAST_ERR!" "From !MM_LAST_LOG!"
goto :doctor_done
:doctor_last_clean
for %%L in ("!MM_LAST_LOG!") do call :row ok "Last run" "no errors in %%~nxL"

:doctor_done
echo.
if defined MM_DOCTOR_FAILED goto :doctor_failed
echo  !ESC![1;38;5;73mEverything checks out.!ESC![0m
endlocal
exit /b 0
:doctor_failed
echo  !ESC![1;31mSomething above needs fixing before the app will start.!ESC![0m
endlocal
exit /b 1

REM ====================================================================
REM  Subroutines
REM ====================================================================

:help
echo Tessellate launcher
echo.
echo Usage: start.bat [options]
echo.
echo   desktop         Start in the app's own window instead of a browser tab
echo   --port N        Serve on port N instead of 8000
echo   --no-browser    Start the server but do not open a browser
echo   --no-update     Skip the update check and run the code that is here now
echo   --reinstall     Rebuild .venv from scratch, then start
echo   --doctor        Check this machine, print a table and exit
echo   --logs          Open the launcher log folder and exit
echo   --shortcut      Create a desktop shortcut for this launcher and exit
echo   --version       Print the version and exit
echo   --help          Show this message and exit
echo.
echo What it does: builds .venv on first run, installs and updates dependencies
echo whenever requirements.txt changes, pulls the latest code first, skipped
echo silently if offline, then starts the server.
echo.
echo Your notes: !MM_DATA_DIR!
echo Set TESSELLATE_DATA_DIR, in the environment or in .env, to move them.
echo.
echo To remove what this script installed, see uninstall.bat --help.
exit /b 0

REM  One line appended to the launcher log. Never echoes to the console:
REM  that already said its piece in colour, and the log wants the plain text.
:log
REM  With the time, so a slow start says which step was slow.
if not defined MM_LOG exit /b 0
>>"!MM_LOG!" echo(!TIME: =0! %~1
exit /b 0

REM  mm_status's twin. The redirect goes first because a value ending in a
REM  digit would turn "echo !VAR!>>file" into a numbered stream redirect.
REM  The line is built into a variable first so the bars in it are never
REM  re-parsed as pipes: delayed expansion happens after the command line
REM  has already been split on its operators.
:status
if not defined MM_STEP_TOTAL exit /b 0
set "MM_ST_LINE=%~1|!MM_STEP_TOTAL!|%~2|%~3|%~4"
if defined MM_SPLASH_FILE >>"!MM_SPLASH_FILE!" echo(!MM_ST_LINE!
call :log "step %~1 of !MM_STEP_TOTAL! - %~2: %~3 [%~4]"
exit /b 0

REM  Polled between phases only. __cancel__ is written by the splash's
REM  Cancel button, see scripts\splash.ps1; anything else in the file is
REM  ignored so a stray write cannot stop a launch. Between phases and not
REM  during one, because killing a pip mid-install leaves a half-written
REM  venv, which is a worse outcome than one more minute of waiting.
:bail_if_cancelled
set "MM_CANCELLED="
if not defined MM_SPLASH_FILE exit /b 0
if not exist "!MM_SPLASH_FILE!.cancel" exit /b 0
findstr /C:"__cancel__" "!MM_SPLASH_FILE!.cancel" >nul 2>nul
if errorlevel 1 exit /b 0
set "MM_CANCELLED=1"
del /q "!MM_SPLASH_FILE!.cancel" >nul 2>nul
del /q "!MM_SPLASH_FILE!" >nul 2>nul
exit /b 0

REM  Two questions, not one: "is the port busy" and "is it busy with US".
REM  The second turns the commonest support message in this project into an
REM  answer rather than an error. netstat rather than a socket, because cmd
REM  has no equivalent of bash's /dev/tcp; it lives in System32, which a
REM  hand-edited PATH can lose, so its absence is reported rather than read
REM  as "the port is free".
:port_check
set "MM_PORT_BUSY="
set "MM_PORT_MINE="
set "MM_PORT_UNKNOWN="
set "MM_PORT_STUCK="
set "MM_PORT_PID="
set "MM_PORT_WAITS=0"
where netstat >nul 2>nul
if errorlevel 1 (
  set "MM_PORT_UNKNOWN=1"
  exit /b 0
)
:port_check_again
set "MM_PORT_BUSY="
REM  LISTENING narrows this to a server socket, so a remote address that
REM  happens to end in the same port number cannot be mistaken for one. -o
REM  adds the owning process id as the fifth column.
for /f "tokens=5" %%L in ('netstat -ano -p TCP 2^>nul ^| findstr /C:":!MM_PORT! " ^| findstr /I /C:"LISTENING"') do (
  set "MM_PORT_BUSY=1"
  set "MM_PORT_PID=%%L"
)
if not defined MM_PORT_BUSY exit /b 0
where curl >nul 2>nul
if errorlevel 1 exit /b 0
REM  Tessellate, or a copy started before the rename (brand: keep-next)
for /f "delims=" %%H in ('curl -fsS --max-time 3 "http://127.0.0.1:!MM_PORT!/health" 2^>nul ^| findstr /C:"Tessellate" /C:"MemoryMap AI"') do set "MM_PORT_MINE=1"
if defined MM_PORT_MINE exit /b 0
REM  **A Tessellate that holds the port and does not answer (INBOX 1637).**
REM  "Port 8000 is already in use by another program" was the launch the
REM  owner saw "sometimes": the program was the copy they had just closed
REM  (still shutting down) or one that had hung, and the message sent them
REM  looking for some other program. The holder is ours when it is the pid in
REM  this notebook's instance.lock, or its command line names the app. Ours
REM  is waited for (up to five more tries, about 25 seconds: a copy closing
REM  lets go of the port, a busy one answers); another program is not, and
REM  keeps the old message.
call :port_pid_is_ours
REM  A holder that ended while it was being asked about has let the port go:
REM  look again, rather than call a copy that just closed another program.
if not defined MM_PORT_OURS if !MM_PORT_WAITS! LSS 5 (
  tasklist /FI "PID eq !MM_PORT_PID!" /NH 2>nul | findstr /C:" !MM_PORT_PID! " >nul 2>nul
  if errorlevel 1 (
    set /a MM_PORT_WAITS+=1
    ping -n 2 127.0.0.1 >nul 2>nul
    goto :port_check_again
  )
)
if not defined MM_PORT_OURS exit /b 0
if !MM_PORT_WAITS! GEQ 5 (
  set "MM_PORT_STUCK=1"
  exit /b 0
)
set /a MM_PORT_WAITS+=1
if !MM_PORT_WAITS! EQU 1 echo  !ESC![1;38;5;73m[..]!ESC![0m Tessellate is already on port !MM_PORT! and has not answered yet. Waiting for it...
call :log "port !MM_PORT! held by Tessellate (pid !MM_PORT_PID!), not answering, wait !MM_PORT_WAITS!"
ping -n 3 127.0.0.1 >nul 2>nul
goto :port_check_again

:wait_for_old_copy
set /a MM_WAITED=0
:wait_for_old_again
tasklist /FI "PID eq !MM_RESTART_PID!" /NH 2>nul | findstr /C:" !MM_RESTART_PID! " >nul 2>nul
if errorlevel 1 exit /b 0
set /a MM_WAITED+=1
if !MM_WAITED! GEQ 30 exit /b 0
ping -n 2 127.0.0.1 >nul 2>nul
goto :wait_for_old_again

REM  The port is held by something that is not a Tessellate answering on it
REM  (INBOX 1641, the owner: "it should be able to auto go to another port").
REM  The next free one of the 20 above it is taken for this launch, and what
REM  held the old one goes to the log (image name and pid), so a copy that
REM  outlived its window can be found. The app and the browser read the new
REM  port from TESSELLATE_PORT and MM_URL.
:port_next_free
set "MM_PORT_WAS=!MM_PORT!"
set "MM_PORT_HOLDER="
for /f "tokens=1" %%I in ('tasklist /FI "PID eq !MM_PORT_PID!" /NH 2^>nul ^| findstr /V /C:"INFO:"') do if not defined MM_PORT_HOLDER set "MM_PORT_HOLDER=%%I"
call :log "port !MM_PORT_WAS! held by !MM_PORT_HOLDER! (pid !MM_PORT_PID!), looking for a free port"
for /l %%P in (1,1,20) do if defined MM_PORT_BUSY (
  set /a MM_PORT=MM_PORT_WAS+%%P
  call :port_listening
)
if defined MM_PORT_BUSY (
  set "MM_PORT=!MM_PORT_WAS!"
  exit /b 0
)
set "TESSELLATE_PORT=!MM_PORT!"
call set "MM_URL=%%MM_URL::!MM_PORT_WAS!=:!MM_PORT!%%"
call :port_pid_is_ours
if defined MM_PORT_OURS (
  echo  !ESC![1;38;5;73m[..]!ESC![0m Port !MM_PORT_WAS! is held by another copy of Tessellate, so this time it uses port !MM_PORT!.
  echo       To close the other copy, open Settings, About, Running copies.
) else (
  echo  !ESC![1;38;5;73m[..]!ESC![0m Port !MM_PORT_WAS! is in use by another program, so this time Tessellate uses port !MM_PORT!.
)
call :log "port !MM_PORT_WAS! busy, using !MM_PORT!"
exit /b 0

:port_listening
set "MM_PORT_BUSY="
for /f "tokens=5" %%L in ('netstat -ano -p TCP 2^>nul ^| findstr /C:":!MM_PORT! " ^| findstr /I /C:"LISTENING"') do set "MM_PORT_BUSY=1"
exit /b 0

REM  Whether MM_PORT_PID is this app: the notebook's own instance.lock names
REM  it (one line of JSON, pid first), or its command line says tessellate.
REM  A process another user owns has no readable command line, so it reads
REM  as not ours and is never offered for stopping.
:port_pid_is_ours
set "MM_PORT_OURS="
if not defined MM_PORT_PID exit /b 0
set "MM_LOCK_PID="
if exist "!MM_DATA_DIR!\instance.lock" for /f "tokens=2 delims=:," %%A in ('type "!MM_DATA_DIR!\instance.lock" 2^>nul') do if not defined MM_LOCK_PID set /a MM_LOCK_PID=%%A 2>nul
if "!MM_LOCK_PID!"=="!MM_PORT_PID!" (
  set "MM_PORT_OURS=1"
  exit /b 0
)
for /f "delims=" %%R in ('powershell -NoProfile -Command "(Get-CimInstance Win32_Process -Filter ProcessId=!MM_PORT_PID!).CommandLine" 2^>nul ^| findstr /I /C:"tessellate" /C:"memorymap"') do set "MM_PORT_OURS=1"
exit /b 0

REM  The answer to a stuck copy: stop it, on a keypress, and carry on. Never
REM  without asking (it may hold an unsaved edit in its window), and the
REM  default after a minute is to cancel. taskkill /T takes its window and
REM  tray with it; SQLite's journal keeps the notebook whole.
:port_stop_stuck
REM  The splash would sit over the question; closing it shows the console.
if defined MM_SPLASH_FILE del /q "!MM_SPLASH_FILE!" >nul 2>nul
echo.
echo  !ESC![1;33m[^^!]!ESC![0m Tessellate is already running on port !MM_PORT! but is not answering.
echo         It may have frozen, or still be closing.
choice /C SC /N /T 60 /D C /M "        Press S to stop it and start again, or C to cancel: "
if errorlevel 2 (
  call :log "stuck copy on port !MM_PORT! (pid !MM_PORT_PID!) left running, cancelled"
  set "MM_PORT_CANCELLED=1"
  exit /b 0
)
call :log "stopping the stuck copy on port !MM_PORT! (pid !MM_PORT_PID!)"
taskkill /PID !MM_PORT_PID! /T /F >nul 2>nul
set "MM_STOP_TRIES=0"
:port_stop_wait
ping -n 2 127.0.0.1 >nul 2>nul
call :port_check
if not defined MM_PORT_BUSY exit /b 0
if defined MM_PORT_MINE exit /b 0
set /a MM_STOP_TRIES+=1
if !MM_STOP_TRIES! LSS 10 goto :port_stop_wait
exit /b 0

REM  One doctor row: %1 ok, x or warn, %2 label, %3 value, %4 what to try.
REM  The label is padded by hand because cmd has no printf. Every value is
REM  echoed through a delayed-expansion variable so a path with an ampersand
REM  or a bracket in it cannot be re-parsed as a command separator.
:row
set "MM_ROW_MARK=  !ESC![1;38;5;73m[ok]!ESC![0m"
if /i "%~1"=="x" set "MM_ROW_MARK=  !ESC![1;31m[x] !ESC![0m"
if /i "%~1"=="x" set "MM_DOCTOR_FAILED=1"
if /i "%~1"=="warn" set "MM_ROW_MARK=  !ESC![1;33m[^!]!ESC![0m "
set "MM_ROW_LABEL=%~2              "
set "MM_ROW_LABEL=!MM_ROW_LABEL:~0,14!"
set "MM_ROW_VALUE=%~3"
echo(!MM_ROW_MARK! !MM_ROW_LABEL! !MM_ROW_VALUE!
call :log "  [%~1] %~2: %~3"
if /i "%~1"=="ok" exit /b 0
if "%~4"=="" exit /b 0
set "MM_ROW_FIX=%~4"
echo(                      !MM_ROW_FIX!
call :log "       what to try: %~4"
exit /b 0

REM --- Subroutine: read __version__ out of src\tessellate\__init__.py ----
REM  Called with the name of the variable to set (e.g. `call :read_version
REM  MM_VERSION_BEFORE`) - batch has no return value, only "set a variable
REM  in the caller's scope", which `set "%~1=..."` under
REM  enabledelayedexpansion (set at the top of this script) does.
REM
REM  Deliberately left quoted (token 3 of `__version__ = "0.1.3"`, split on
REM  spaces, is `"0.1.3"` with the quotes still on) rather than stripped
REM  here - putting a literal double-quote character inside a batch
REM  `set "VAR=..."` line is exactly the kind of thing this project's own
REM  start.bat has already been bitten by once (see the top-of-file note
REM  on parens inside IF blocks). routes_update.py strips the quotes on
REM  the Python side instead, where it's one `.strip('"')` and not a
REM  cmd.exe quoting puzzle.
:pull_main
REM  Fast-forward the branch this checkout is on: the "main" channel.
git -c http.lowSpeedLimit=1000 -c http.lowSpeedTime=5 -c gc.auto=0 -c maintenance.auto=false fetch --quiet > "!MM_GIT_LOG!" 2>&1
set "MM_GIT_STATUS=!errorlevel!"
if not "!MM_GIT_STATUS!"=="0" exit /b 0
git -c gc.auto=0 merge --ff-only --no-stat "@{u}" > "!MM_GIT_LOG!" 2>&1
set "MM_GIT_STATUS=!errorlevel!"
exit /b 0

:pull_stable
REM  Fast-forward to the newest release tag and no further: the "stable"
REM  channel. `--sort=-v:refname` is git's own version ordering, so v1.10.0
REM  comes before v1.9.0 rather than after it the way a plain sort has it.
git -c http.lowSpeedLimit=1000 -c http.lowSpeedTime=5 -c gc.auto=0 -c maintenance.auto=false fetch --tags --quiet origin > "!MM_GIT_LOG!" 2>&1
set "MM_GIT_STATUS=!errorlevel!"
if not "!MM_GIT_STATUS!"=="0" exit /b 0
set "MM_LATEST_TAG="
for /f "usebackq delims=" %%T in (`git tag -l "v*" --sort^=-v:refname 2^>nul`) do if not defined MM_LATEST_TAG set "MM_LATEST_TAG=%%T"
if not defined MM_LATEST_TAG (
  REM  Not an error and not a lie: the stable channel means "move when a
  REM  release is cut", and no release has been cut. Reported through the
  REM  same failure path as everything else, so one place decides the row.
  echo no release tag to move to on the stable channel > "!MM_GIT_LOG!"
  set "MM_GIT_STATUS=1"
  exit /b 0
)
git -c gc.auto=0 merge --ff-only --no-stat "!MM_LATEST_TAG!" > "!MM_GIT_LOG!" 2>&1
set "MM_GIT_STATUS=!errorlevel!"
exit /b 0

:read_update_plan
REM  One word for what a launch does about updating: ask, off, main or
REM  stable. preferences.json is written one key per line, indent 2, so a
REM  key and its value on one line is the whole of the parse.
set "MM_UPDATE_PLAN=ask"
set "MM_PREFS_FILE=!MM_DATA_DIR!\preferences.json"
if not exist "!MM_PREFS_FILE!" exit /b 0
findstr /I /R /C:"update_choice_made.*true" "!MM_PREFS_FILE!" >nul 2>nul
if errorlevel 1 exit /b 0
set "MM_UPDATE_PLAN=off"
findstr /I /R /C:"auto_update_enabled.*true" "!MM_PREFS_FILE!" >nul 2>nul
if errorlevel 1 exit /b 0
set "MM_UPDATE_PLAN=main"
findstr /I /R /C:"update_channel.*stable" "!MM_PREFS_FILE!" >nul 2>nul
if not errorlevel 1 set "MM_UPDATE_PLAN=stable"
exit /b 0

:read_version
set "MM_VER_TMP="
for /f "tokens=1,2,* delims= " %%A in ('findstr /B "__version__" "src\tessellate\__init__.py" 2^>nul') do set "MM_VER_TMP=%%C"
set "%~1=!MM_VER_TMP!"
exit /b 0
