# Releasing Tessellate

How to cut a version and publish the Windows installer and the Linux package.
Everything after you push a tag is automatic. This page is mostly about the few
things to get right before that.

- [Quick reference](#quick-reference)
- [Before you tag: the checklist](#before-you-tag-the-checklist)
- [Tagging and pushing](#tagging-and-pushing)
- [What happens automatically](#what-happens-automatically)
- [Verifying the release](#verifying-the-release)
- [If something goes wrong](#if-something-goes-wrong)
- [Re-releasing or patching a bad release](#re-releasing-or-patching-a-bad-release)
- [Trying the updater's signature](#trying-the-updaters-signature)
- [Version numbering](#version-numbering)

## Quick reference

For when you have done this before and need the commands:

```
# 1. Bump the version everywhere it lives (see the checklist below)
#    src/tessellate/__init__.py, pyproject.toml, the ?v= stamps in
#    frontend/index.html, offline.html, capture.html, clip.html and
#    desktop-companion.html, and the README's "Version 0.x.y." line

# 2. Rename the changelog header in CHANGELOG.md:
#    "## [Unreleased]"  ->  "## [0.4.0] - 2026-10-20"

# 3. Commit
git add src/tessellate/__init__.py pyproject.toml README.md \
  frontend/index.html frontend/offline.html frontend/capture.html \
  frontend/clip.html frontend/desktop-companion.html \
  CHANGELOG.md
git commit -m "Release 0.4.0" && git push

# 4. Tag and push the tag: this is what triggers the release
git tag v0.4.0
git push origin v0.4.0

# 5. Watch https://github.com/Braydenh563/Tessellate/actions
#    Jobs run as: resolve-version, github-release, then
#    build-windows-installer and build-linux-package in parallel
#    (about 10 to 15 minutes each). When all are green, the .exe, the
#    installer's .sig and .vsig, the Linux .tar.gz and the Linux .zip are attached.
```

Cannot push a tag from where you are working (a credential without tag-ref
permission, a tag protection rule)? Skip steps 4 and 5: open the Actions tab,
pick **Release**, choose **Run workflow** and enter the version (`0.4.0`, with no
leading `v`). The workflow creates the tag itself as part of creating the
release. Pushing the tag was only ever a convenience.

Nothing else is built or uploaded by hand.

## Before you tag: the checklist

Four things must be true before the tag. The pipeline reads the first three and
does not set them for you; the fourth only you can run.

### 1. Bump the version everywhere it lives

`__version__` in `src/tessellate/__init__.py` is the source of truth. It shows in
**Settings, About**, in the Windows installer's file properties, and is what the
in-app update check (`GET /update/check`) compares against GitHub's latest
release tag. **A tag that disagrees with it stops the release**: the first job
of `release.yml` compares the two and fails before anything is built, and
the workflow reads the installer's own version from this file too and passes it
to `installer.iss` as `/DMyAppVersion` (which refuses a `TESSELLATE_VERSION` that
says otherwise).

The same number is written in more places. Some have a lint that fails the build
if they are missed, and the rest you must remember:

| Place | Checked by |
| --- | --- |
| every `?v=` stamp in `frontend/index.html` | `tests/test_asset_cache_busting.py` |
| every `?v=` stamp in `frontend/offline.html` | `tests/test_version_agreement.py` |
| the README's "Version 0.x.y." line | `tests/test_readme_freshness.py` |
| `pyproject.toml`, the `version` line | `tests/test_version_agreement.py` |
| the same stamps in `capture.html`, `clip.html` and `desktop-companion.html` | nothing: do it by hand |

The README line is also where the test count, the tool count and the skill count
are checked, so a release is a good moment to read the README against the app.

### 2. Rename the changelog header

`CHANGELOG.md` keeps everything not yet released under `## [Unreleased]`. Before
tagging, rename that header to the version and today's date:

```diff
-## [Unreleased]
+## [0.4.0] - 2026-10-20
```

Then add a fresh, empty `## [Unreleased]` above it for the next round of work:

```markdown
## [Unreleased]

## [0.4.0] - 2026-10-20
### Added
...
```

This matters beyond bookkeeping. The `github-release` job searches
`CHANGELOG.md` for a header that matches the tag's version and uses that section
as the release description. Skip the rename and the match comes back empty. The
release is still created, with GitHub's generic list of commits in place of your
changelog entry.

### 3. CI is already green

Push only from a state where CI passes on the branch you are releasing from. The
release workflow does not run the test suite: it trusts that the tagged code
already passed CI. For a change to the packaging itself (`tessellate.spec`,
`installer.iss`, the workflow), check that **Package check**
(`.github/workflows/package-check.yml`) is green too. It builds the frozen Windows
app and the installer, installs them silently, starts the app, upgrades over the
previous release and uninstalls, so a packaging break shows up before release
day. It runs on every merge into main, weekly, and on a pull request that touches
what the bundle is made of. It publishes nothing.

The release also needs the `UPDATE_SIGNING_KEY` repository secret. The installer
is signed with it (`packaging/sign_release.py`), the app pins the public key
(`core/update_verify.py`), and a release without the secret stops at that step. So
does one the app itself would refuse: the step reads its signatures back with the
app's own check. The first release with a `.vsig` needs
[the trial](#trying-the-updaters-signature) before it.

### 4. The week and the bad days still pass

CI does not run these: they start real servers and a browser, and take about
half an hour together. Each prints a line for every day or scenario and exits 1
when a word was lost or the app did not come back by itself. Linux, with the
project's `.venv`.

```
node scripts/soak.js 50            # a working week, then its backup restored and compared
node scripts/soak.js 5000          # the same week in a large notebook
PYTHONPATH=src:. .venv/bin/python scripts/bad_days.py      # full disk, read-only folder, held file, wrong clock (as root)
node scripts/bad_days_browser.js   # server gone while typing, two windows and a phone, asleep
PYTHONPATH=src:. .venv/bin/python scripts/kill_points.py   # killed at every write of a save, import, backup, restore
```

## Tagging and pushing

```
git tag v0.4.0
git push origin v0.4.0
```

The tag format matters. The workflow triggers on **`v*`**
(`.github/workflows/release.yml`), and it strips the leading `v` to get the
version it bakes into the installer. Always tag `v0.4.0`, never `0.4.0` alone.

Tag a commit that is already on `main`, or whichever branch you release from.
Tagging a branch tip that has not been merged ships code nobody else has
reviewed.

## What happens automatically

Pushing the tag starts `.github/workflows/release.yml`. It has four jobs:

**1. `resolve-version`** (seconds). Works out the version and the tag from the tag
push or from the manual run's input.

**2. `github-release`** (about 30 seconds). Creates the GitHub Release for the
tag, with its description taken from `CHANGELOG.md`'s matching section.

**3. `build-windows-installer`** (about 10 to 15 minutes, on `windows-latest`),
after the release exists:

- Installs a trimmed dependency set, then fastembed and ONNX Runtime from
  `requirements/extras/semantic.txt`, and fetches the bundled models
  (`packaging/fetch_bundled.py`) from the commits in
  `src/tessellate/data/bundled_pins.json`. A file whose size or sha256 is not the
  pinned one fails the build. `tessellate.spec` leaves out torch and
  sentence-transformers (the engine before) by name.
- Runs PyInstaller against `packaging/windows/tessellate.spec`. It is a onedir
  build: a onefile build would re-extract itself on every launch, a poor fit for
  an app meant to open like a normal desktop app.
- **Smoke-tests the frozen app.** It starts the built executable on a scratch data
  folder and fails the release unless the app serves its page within a minute
  and, with the Offline lock on, finds a saved note by meaning and reads the words
  in a picture. Before that it checks the build folder's own file list for every
  pinned model and everything the picture reader opens
  (`packaging/frozen_smoke.py --bundle dist/Tessellate`).
- Runs Inno Setup against `packaging/windows/installer.iss` with
  `/DMyAppVersion=` the version in `src/tessellate/__init__.py`; it refuses a
  `TESSELLATE_VERSION` (the tag) that differs.
- Signs the installer for the in-app updater, then uploads
  `Tessellate-Setup-<version>-windows-x86_64.exe`, its `.sig` (the hash) and its
  `.vsig` (the version and the hash) to the release.
  The WiX `.msi` steps are present but run only when the repository variable
  `TESSELLATE_MSI` is `on`: its toolkit's licence terms stopped the release build.

**4. `build-linux-package`** (about 10 to 15 minutes, on `ubuntu-latest`), in
parallel with the Windows job:

- Installs GTK and WebKit for pywebview's Linux backend, then the same trimmed
  dependency set without the system-tray pieces.
- Runs PyInstaller against `packaging/linux/tessellate.spec` and smoke-tests the
  result the same way.
- Uploads `Tessellate-<version>-linux-x86_64.tar.gz` and a `.zip` of the same
  build. The tarball is the one to recommend: a zip does not reliably carry the
  executable bit, and a launcher without it cannot be started.

Nothing is published to PyPI, on purpose. The app ships through GitHub Releases,
not as something you `pip install`; the reason is in the comment at the top of
`release.yml`.

## Verifying the release

1. Open the [Actions tab](https://github.com/Braydenh563/Tessellate/actions)
   and confirm every job finished green. The two build jobs are the ones that can
   genuinely fail (a dependency drifting, an Inno Setup syntax error, PyInstaller
   missing a hidden import), so watch them rather than assume.
2. Open the [release itself](https://github.com/Braydenh563/Tessellate/releases)
   and confirm:
   - the description matches what you wrote in `CHANGELOG.md`, not GitHub's
     generic notes (a sign the header rename was missed);
   - `Tessellate-Setup-<version>-windows-x86_64.exe`, its `.sig` and `.vsig`,
     the Linux `.tar.gz` and the Linux `.zip` are all attached.
3. **If you can reach a Windows machine, run the installer once.** The pipeline
   proves the build starts and serves its page, and the Package check proves a
   silent install works. Neither is a person double-clicking the installer on a
   real profile, which is the step that is still "should work" rather than
   "verified". It is worth closing on the first release after any packaging
   change.

## The bundled models

`src/tessellate/data/bundled_pins.json` names the search model, the speech model
and the ONNX Runtime and fastembed versions the installers carry, with each
file's commit, size, sha256 and licence. It also names the two models that read
text in pictures; `"only": "windows"` keeps them to the Windows installer, where
the reader adds about 27 MB. `TESSELLATE_BUNDLE_FOR=windows` makes a build here
carry what the Windows one does, to try it.

`.github/workflows/model-pins.yml` looks upstream every Tuesday, and when you run
it from the Actions tab. When something is newer it fetches it, runs the quality
tests on the new files beside the old, and opens a pull request only if they pass.
Merging it is your decision and does two things: the next installer carries the new
files, and Check for a newer version in Settings, Packages offers the model to
people who press it (the app reads the pins file on `main`).

- **It needs one setting**: Settings, Actions, General, "Allow GitHub Actions to
  create and approve pull requests".
- **The other checks don't start by themselves** on a pull request a workflow
  opened. Close it and reopen it to run them.
- **ONNX Runtime and fastembed wait 30 days** after a release, like every
  dependency. Running the workflow by hand with `skip_wait` proposes one sooner. A
  model is proposed at once.
- **A newer model of the same family** (a BGE Small v2) is named in the pull
  request, never switched to: another model means indexing every note again.
- **A newer model for reading pictures** ends the run red, for a person: no quality
  test covers those. Try it with `python scripts/ocr_bench.py`, then pin it by hand.
- **A red run** means something only a person can settle, such as a changed licence
  or a file that moved. The run's summary names it.
- **If a newer model needs newer code**, raise `format` in the pins file and
  `PINS_FORMAT` in `core/bundled_updates.py` together. An app that knows only the
  older format then offers an app update in place of a model it could not run.

- **Old against new.** The files pinned now are measured with the engine pinned now
  (`tests/_bundled_evals.py` writes the answers to a file), then the new engine is
  installed and compared with that file.

To try the quality tests by hand, see the top of
`tests/test_bundled_model_evals_2907.py`.

## If something goes wrong

**A build job fails.** Read its log on the Actions tab. PyInstaller failures
usually name a missing hidden import: add it to the matching spec file's
`hiddenimports` list (the app's own modules are all listed already, by file).
Inno Setup failures usually name a bad path, or a tag that does not match
`__version__`. Fix the file, commit, and re-tag (next section). There is no
way to re-run just the failed job against the same tag with a fix, because the fix
has to be in the tagged commit.

**The smoke test fails.** The frozen app did not answer on its port within a
minute. The job prints the app's own `desktop-stdio.log`, which is where a startup
crash lands.

**The changelog section is empty, or generic notes appeared.** The header rename
in `CHANGELOG.md` did not match the tag's version exactly (a typo, or a version
that differs from what you tagged). Edit the release description by hand on
GitHub. There is no need to re-tag, because the changelog text does not affect the
build.

**You tagged the wrong commit, or want to change something before anyone
downloads it.** See the next section, and do not force-push the tag.

## Re-releasing or patching a bad release

**Never force-push an existing tag.** If `v0.4.0` is wrong, do not move it. Delete
it and the release, then ship the fix as `v0.4.1`:

```
# Delete the tag locally and on GitHub
git tag -d v0.4.0
git push origin :refs/tags/v0.4.0

# Also delete the GitHub Release itself (Releases page, the release, Delete)
# so a stale asset does not linger under a tag that no longer exists.
```

Then fix the problem, bump to `0.4.1`, and go through the checklist again from the
top. A version number burned on a bad build is cheap to skip, and not worth
fighting the tag to reuse.

## Trying the updater's signature

The updater used to check only that the owner signed an installer, not which version
it was, so someone who could edit the release listing could offer a genuine old
installer as the newest. A second file, `.vsig`, signs the version and the hash
together. Try it once, as a pre-release, before the first real release that has it.
It takes a Windows machine with 0.8.0 installed. **Nothing here has been run yet.**

1. On a branch, bump the version to `0.8.1` in every place in the checklist and push
   it. The number is used up by the trial. It must be three plain numbers: the
   app's version picker takes nothing else.
2. Actions, **Release**, **Run workflow**: choose that branch, version `0.8.1`, and
   tick **trial**. That makes a pre-release which is not "latest". Installs that
   check for updates are still offered 0.8.0; people who turned on betas do see it.
3. When it is green, check that the release has the `.exe`, `.exe.sig` and
   `.exe.vsig`, and that `https://github.com/Braydenh563/Tessellate/releases/latest`
   still opens 0.8.0.
4. Download the three files into one folder. The first command must say `checked`,
   the second must refuse the `.vsig`:

   ```
   python packaging/sign_release.py --check --version 0.8.1 <the .exe>
   python packaging/sign_release.py --check --version 9.9.9 <the .exe>
   ```

5. On the 0.8.0 machine: Settings, About, pick v0.8.1 from the version list and
   install it. It must install and reopen as 0.8.1. This is the old signature, read by
   an app that knows only that one.
6. In 0.8.1, pick v0.8.1 again and install it. It must install. This is the new one.
7. Now the attack, on the trial release only. Take 0.8.0's `.exe` and `.exe.sig`,
   rename both to 0.8.1's names, and upload them over the trial's, leaving its
   `.vsig` alone (`gh release upload v0.8.1 <the two files> --clobber`). In 0.8.1,
   install v0.8.1 once more. It must say the installer is not signed as the version it
   was offered as, and nothing may be installed.
8. Delete the trial release and its tag (the commands are under
   [Re-releasing](#re-releasing-or-patching-a-bad-release)).

If step 5 or 6 refuses, do not release: read Settings, Logs, and fix that first.

### Ending the old signature

An app takes the old `.sig` alone only for a version no newer than `HASH_ONLY_UP_TO`
in `core/update_verify.py`, which names the one release that carries both: 0.9.0. If
the first real release with a `.vsig` has another number, set it to that number. For
the release after it, set it to `None`; a test goes red until you do. From then on
the app installs nothing without a `.vsig`, so the version list can no longer go back
to 0.8.0 or older, which have none. Those are downloaded from the releases page.

Keep writing `.sig` after that, for as long as anyone may still be on 0.7.0 or
0.8.0: it is the only signature those two can read.

## Version numbering

This project is `0.x` while it stabilises (see the README's status line and
`CHANGELOG.md`'s own header). Loosely:

- **Patch** (`0.3.0` to `0.3.1`): bug fixes, no new features, nothing that changes
  how existing features behave.
- **Minor** (`0.3.0` to `0.4.0`): new features and meaningful behaviour changes,
  the normal case for most releases at this stage.
- The criterion for `1.0` is written: the gates in `docs/ROADMAP.md`, "The road
  to 1.0: milestones with exit criteria". A build passes them or it does not.
