# Security policy

## Tessellate's security model, in short

Tessellate is a **local-first, single-user app that runs on your own
machine.** By default it listens on `127.0.0.1` only, so nothing on your network
can reach it, and it never sends your notes to the cloud. Your data lives in a
folder on your disk (`data/` beside a source checkout, or your per-user app
folder when installed). Access to the app is gated behind a password you choose
on first run (bcrypt-hashed, stored locally). On a computer only you use, you can
turn the sign-in off; another device and your private notes still ask for the
password.

Letting another device in is a switch you turn on yourself (Settings, Account &
security). It always requires the password, and the network side is HTTPS with a
certificate generated on your computer. [`docs/PRIVACY.md`](docs/PRIVACY.md)
describes this, what can touch the network, and the browser protections in full.

Because of this design, the most important protections for your notes are the
ones your operating system already provides:

- **Encryption at rest.** The database is a plain SQLite file. If your notes are
  sensitive, enable full-disk encryption (BitLocker on Windows, FileVault on
  macOS, LUKS on Linux). SQLCipher is deliberately *not* bundled: it needs a
  native dependency on every platform for a single-user local file, and disk
  encryption covers the same threat more simply. What the app encrypts on its own
  is **private notes**: AES-GCM under a key derived from your password with
  scrypt.
- **Secrets.** A model API key and the MCP tool server's token are kept in
  the operating system's protected store (Windows DPAPI, the macOS Keychain,
  the Linux Secret Service), or where there is none in owner-only files under
  `secrets/` in the data folder; never in `preferences.json` or a backup.
- **Backups.** The app takes a daily local snapshot into your data folder, and
  Settings can write a full backup, which you can seal with a password. A
  snapshot or an unsealed backup is as sensitive as the database, so keep it
  somewhere you trust.

## Phone and other devices

Off by default. When you turn on "Allow other devices on this network"
(Settings, Account & security, with your password), this is what holds:

**Protected**

- **Encrypted on the network by default.** Other devices reach a separate
  HTTPS port (TLS 1.2 or newer). Plain http on that port only answers with a
  redirect to https, unless you turn on "Also allow plain http on this
  network" (off by default; on, others on the network can read your password
  and sign-in cookies). The plain-http port stays on `127.0.0.1`.
- **A certificate made on this computer.** A small certificate authority in
  `lan-tls/` (folder 0700, keys 0600, re-checked at every start, never in a
  backup) signs the server certificate. It is name-constrained to private
  addresses, `.local` and this computer's own names, so even a stolen key
  cannot vouch for a bank's site on a phone that trusts it. Settings and the
  terminal show both SHA-256 fingerprints: compare them with what the phone
  shows before you trust it.
- **Only networks you allowed.** The port is open only on a network you
  allowed from this computer, only to private or link-local addresses, and
  it closes when the computer moves elsewhere or goes unused for 14 days.
- **The password, and this computer's yes.** Every device signs in with the
  password (eight characters or more before the switch turns on). A new
  device is then held until you press Allow on this computer ("Ask before a
  new device signs in"). Wrong
  passwords earn growing waits per device (an IPv6 device by its /64, so it
  cannot dodge them by changing address) and across all devices together.
- **No browser tricks.** A page on another site cannot use your browser to
  reach the app: the Host check refuses a name that is not this computer's
  (the `TESSELLATE_LOCAL_NAME` `.localhost` name only from this computer
  itself), the Origin check refuses requests another site caused, and the
  session is a header, not a cookie. The one cookie, for pictures and files,
  is `HttpOnly`, `SameSite=Strict` and `Secure` over https.
- **The computer stays the computer's.** A device on the network reads and
  writes notes. It cannot turn the network on, allow a network or a device,
  change where files or backups land, point the app at another server,
  install, update, restore, delete a backup or a log, start a model
  download, use the PIN or reset the password.

**Not protected**

- **A lost phone that is still signed in.** Its session lasts until it is
  idle for your sign-in timeout (12 hours by default) and at most 7 days. On
  this computer, Remove the device (Other devices) or choose Lock everywhere
  now; changing the password also ends every other session.
- **Someone who knows your password** and whose device you allowed. Private
  notes open on a device that gave the password.
- **Trusting the warning without comparing fingerprints.** The first visit
  before the certificate is installed can be intercepted on a hostile
  network; the fingerprint check is what tells you it was not.
- **A typed `http://` address on a hostile network**, before the phone has
  seen the app over https once: the redirect itself can be intercepted.
  Open the `https://` address or the QR code Settings shows.
- **A device with the password can still read everything it is shown**, and
  can see that this notebook exists on the network (the version on
  `/health`).

## Threat model

What this app protects, where the lines are, who might try to cross them, and
what stops each attempt. Every mitigation names the code or the test that
holds it (tests in `tests/`, code under `src/tessellate/` or `frontend/`); a
**gap** names its open row in `docs/roadmap/LEDGER.md`. Written 2026-11-14
(L-world-class-18); a change to a boundary changes its row here.

**Assets.** The notes, documents, boards and attachments (the SQLite file and
the data folder); private notes and private spaces, and the key that opens
them; the password and the sessions it grants; secrets (a model API key, the
MCP token, the LAN certificate authority's key); backups and exports; and the
computer itself, which the installers, the code runner and the file readers
all touch.

**Trust boundaries.**

1. **Localhost**: the browser and this server on `127.0.0.1`, with other
   sites' pages open in the same browser.
2. **LAN mode**: other devices on a network you allowed, over HTTPS.
3. **Private notes and private spaces**: sealed text inside the same file.
4. **Model output**: whatever a model writes, shown on the page or turned into
   a tool call.
5. **Web search and fetched pages**: text from outside, and addresses the
   server is asked to reach.
6. **Imported files**: uploads, imports from other apps, attachments.
7. **The MCP tool server**: an outside client acting on the notebook.
8. **Downloads that run code**: updates, extras, models.

**Attackers.** A page open in another tab (cross-site requests, DNS
rebinding); a device on the same network; someone with the computer, its disk
or another account on it; the author of a web page, a clipped page or an
imported file (prompt injection, crafted files); the model itself, by mistake
or because something steered it; a local process or MCP client; whoever could
tamper with a download.

| # | Threat | Boundary | What stops it | Status |
| --- | --- | --- | --- | --- |
| T1 | Another site's page sends a request to the app | 1 | The Origin check refuses it before anything reads it (`OriginCheckMiddleware`, `core/security.py`; `test_a_request_from_another_site_is_refused`, `test_a_write_from_another_site_is_refused_too`, `test_the_null_origin_of_a_sandboxed_frame_is_not_trusted`); the session is a header, not a cookie | Mitigated |
| T2 | A DNS-rebinding page reaches the loopback port as same-origin | 1, 2 | The Host check refuses a name that is not this computer (`HostCheckMiddleware`, `core/security.py`; `test_a_name_that_is_not_this_computer_is_refused_on_loopback_too`, `test_a_non_loopback_host_header_is_refused`) | Mitigated |
| T3 | Guessing the password | 1, 2 | Growing waits per device and overall (`_refuse_if_throttled`, `api/routes_auth.py`; `test_wrong_passwords_earn_a_growing_wait`, `test_wrong_passwords_for_the_switch_are_throttled_like_an_unlock`); a large body before sign-in is refused unread (`BodyCapMiddleware`, `core/security.py`; `test_a_huge_body_before_sign_in_is_refused_unread`) | Mitigated |
| T4 | A session token outlives its device | 1, 2 | Idle expiry and a hard cap (`test_a_token_left_alone_too_long_stops_working`, `test_a_token_kept_busy_still_expires_eventually`); expiry drops the private key too (`test_expiry_forgets_the_private_note_key_too`) | Mitigated; a lost phone still signed in is under "Not protected" above |
| T5 | Script injected through a note, a title or model text | 1, 4 | The CSP refuses inline script and style (`build_csp`, `core/security.py`; `test_the_policy_refuses_inline_script_and_style`, `test_the_policy_closes_the_usual_bypasses`); no `innerHTML` built from values (`test_no_innerhtml_assignment_interpolates`); Markdown is built as DOM nodes (`renderMarkdown`, `frontend/js/navigation.js`); every link goes through `safeHref` (`frontend/js/notes-list.js`; `test_every_url_sink_the_audit_named_goes_through_safe_href`) | Mitigated |
| T6 | Model output smuggles data out in an image or a link | 4 | The CSP names no remote host, so no remote image or request is made (`test_the_policy_names_no_remote_host`) | Mitigated |
| T7 | Eavesdropping or interception on the network | 2 | HTTPS only, with a certificate made on this computer (`test_a_new_address_gets_a_certificate_that_names_it`) | Mitigated; the first visit before the fingerprint check is under "Not protected" above |
| T8 | A device on the network does what only this computer should | 2 | Off by default and bound to loopback (`test_it_is_off_by_default_and_binds_loopback`); turning it on needs the password and cannot come from preferences (`test_turning_it_on_needs_the_current_password`, `test_put_preferences_cannot_turn_it_on`); a new device is held until allowed here (`hold`, `core/lantrust.py`); admin routes are this computer's only (`this_computer_only`, `api/this_computer.py`; `test_the_phone_cannot_turn_the_network_on_or_remake_its_certificate`, `test_a_phone_cannot_loosen_the_lan_options_or_allow_a_network_even_with_the_password`); an untrusted network stays closed and the mode ends after 14 days unused (`test_a_network_marked_untrusted_stays_closed_even_with_any_network`, `test_lan_mode_switches_itself_off_after_fourteen_days_unused`) | Mitigated |
| T9 | Private words read from the disk, a backup or an export | 3 | AES-GCM under a scrypt-derived key (`derive_kek` and `encrypt`, `core/crypto.py`; `test_the_private_note_key_uses_a_slow_kdf`, `test_everything_in_a_private_space_is_ciphertext_at_rest`); going private scrubs the plain words (`test_making_a_note_private_leaves_none_of_its_words_in_the_file`, `test_a_backup_and_the_export_zip_carry_none_of_its_words`) | Mitigated |
| T10 | Private notes opened by a session that never gave the password | 2, 3 | Per-session grants (`VaultScope`, `api/routes_auth.py`; `test_a_network_unlock_does_not_open_private_notes_for_a_session_without_a_password`, `test_the_vault_stays_locked_with_an_auto_session`); the AI reads a private space only from a chat opened inside it (`test_the_ai_reads_a_private_space_only_from_a_chat_opened_inside_it`) | Mitigated |
| T11 | A space taken for a wall between people | 3 | A space organises; it is not a boundary (Scope notes below). The guard only refuses a request that names no space (`SpaceGuard`, `api/app_guards.py`) | By design |
| T12 | Text from outside steers the agent to send data out or change notes | 4, 5, 6 | Outside text arrives fenced under a rule saying so (`fence`, `ai/fence.py`; `test_an_instruction_in_a_note_arrives_fenced_under_a_rule_that_says_so`, `test_a_note_cannot_close_its_own_fence`); once a turn has read outside text, every outbound and write tool parks for a confirm, which now includes the browser tools that open or follow a page (`parks_when_tainted`, `ai/agent_policy.py`; `test_a_page_that_says_follow_me_cannot_load_without_a_card`; `test_after_a_web_read_every_write_parks`, `test_an_imported_note_found_by_search_taints_the_turn`, `test_an_instruction_in_a_web_result_is_fenced_and_cannot_reach_out_or_delete`), and so does every later step of the same run (`ai/agent_turn.py`, `OutsideSeen`; `test_a_later_step_still_asks`) | Mitigated for actions; the words of an answer can still be steered, so read an answer drawn from the web as the web |
| T13 | An injection plants a standing instruction for later turns | 4, 5 | A remembered preference is only proposed until you accept it (`ai/tools/tool_learn.py`); `save_skill` is a write and parks in a tainted turn (T12) | Mitigated |
| T14 | The model deletes or overwrites by mistake | 4 | A destructive tool always parks with a card (`test_a_destructive_tool_under_the_limit_is_parked_with_a_card`) | Mitigated |
| T15 | The server is made to reach this machine or the local network (SSRF) | 5 | One guard for every outside address (`assert_public_url` and `public_addresses`, `core/security.py`; `test_the_guard_refuses_every_way_in`, `test_reader_refuses_a_link_that_points_at_this_machine`, `test_reader_refuses_a_redirect_into_the_local_network`); the address checked is the one connected to (`test_the_checked_address_is_the_one_connected_to`); every module that reaches the network is listed (`test_every_module_that_reaches_the_network_is_written_down`); the local search engine listens on loopback only (`test_searxng_is_published_to_loopback_only`); the assistant's browser tools fetch through the same guard, and `browser_follow` takes only a link the open page has (`ai/tools/tool_browser.py`; `test_follow_only_takes_a_link_the_page_has`, `test_off_means_off`) | Mitigated |
| T16 | A fetched page carries script into the reader | 5 | The reader keeps text and structure only (`test_reader_strips_scripts_and_markup`); the browser tools hand the model that same text, fenced as data (`test_page_text_is_fenced_as_data_before_the_model_reads_it`) | Mitigated |
| T17 | An uploaded file runs as script, or a stored name escapes the folder | 6 | Anything but a picture or a PDF is served as `application/octet-stream` under a `sandbox` policy (`download_file`, `api/routes_files.py`; `test_an_attachment_is_never_served_as_script`); `test_a_stored_name_outside_the_folder_is_not_served` | Mitigated |
| T18 | A zip, XML or Word bomb exhausts the machine | 6 | Unpacked-size caps (`core/zipread.py`, `entry/app_import.py`, `api/wb_import.py`, `core/docview.py`; `test_a_zip_too_large_unpacked_is_refused`, `test_an_evernote_file_with_an_entity_bomb_is_refused_not_expanded`) | Mitigated |
| T19 | A crafted PDF, Word file or picture exploits a parser | 6 | pypdfium2, markitdown, the Word reader, Pillow and the OCR readers run in a child process with a time limit and, on Linux, an address-space cap (`core/parse_guard.py`; `test_a_parser_that_never_returns_is_stopped_and_the_next_file_reads`, `test_a_huge_allocation_fails_in_the_child_not_the_server`, `test_a_parser_that_crashes_the_interpreter_leaves_the_server_up`, `test_the_server_survives_a_document_that_hangs_and_says_why`); the child still runs with the notebook's rights | Mitigated for hangs and crashes; Windows has the time limit only (L-world-class-690) |
| T20 | Code in a code document escapes its runner | 6 | An opaque-origin sandbox with no network and its own policy (`api/run_sandbox.py`; `test_the_policy_is_an_opaque_origin_with_no_network`, `test_the_apps_own_policy_is_not_widened_for_it`) | Mitigated |
| T21 | An MCP client reads or changes more than it should | 7 | A per-notebook token (`mcp_server.py`; `test_a_client_without_the_token_is_refused_and_one_with_it_is_served`); reads only until the writes switch is on (`test_a_client_sees_only_readers_until_writes_are_switched_on`); no destructive tool, even by name (`test_no_destructive_tool_is_offered_or_run_by_name`); private notes never listed (`test_a_private_note_is_neither_listed_nor_readable`); a token scoped to categories or tags reads, lists, searches, counts and walks the graph inside its scope only, an id outside reads as missing, writes may not move a note out, and only scopable tools are offered (`tests/test_mcp_scope.py`, `core/mcp_scope.py`) | Mitigated |
| T22 | A tampered update | 8 | A digest and a pinned signing key (`test_a_download_that_does_not_match_its_digest_is_never_started`, `test_a_pinned_key_requires_a_valid_signature`); the signature names the version and the file, and only a newer version is installed unless you pick an older one by its number, which must be signed as that one (`test_an_older_installer_offered_as_a_newer_version_is_refused`, `test_a_stripped_manifest_does_not_let_an_old_installer_through`, `test_an_older_release_picked_by_its_number_installs`); the file is saved under the one name its version has, never one the listing gives (`test_only_the_installers_own_file_name_is_taken`) | Mitigated from the first release after 0.8.0; 0.7.0 and 0.8.0 check the hash alone, so update them |
| T23 | A tampered extra or model file | 8 | Downloaded extras are https with a pinned sha256 (`test_every_download_is_pinned_https_with_a_sha256_and_a_size`, `test_a_hash_mismatch_is_refused_and_nothing_is_kept`); pip is only given names from the allowlist (`api/routes_settings_extras.py`). Every pip extra is bounded to a floor and the next major by a pip constraint (`core/extras.py` `EXTRA_BOUNDS`, `test_every_pip_extra_is_bounded`); each catalogue embedding model is fetched at a pinned commit and its weights must hash to pinned sha256s or are removed (`test_weights_that_differ_are_refused_and_removed`). Each pip extra installs from a universal hashed lock (`requirements/extras/`, `pip install --require-hashes --no-deps`; `tests/test_extras_locks_691.py`), and a model typed by name is fetched unpinned | **Partly mitigated**: pip extras are hash-locked (L-world-class-691); a model typed by name stays unpinned |
| T24 | Secrets leak into a backup or a log | all | No key file or API key in a backup (`test_the_full_backup_zip_carries_no_key_file_and_no_api_key`); the OS store or an owner-only file (`test_without_a_keyring_the_key_is_an_owner_only_file`); a password in a model address is never logged, and a value cannot forge a log line (`test_a_model_address_typed_with_a_password_is_logged_without_it`, `test_a_logged_value_cannot_forge_a_second_line`) | Mitigated |
| T25 | Another account or process on this computer | 1 | The data folder is its owner's only (`test_the_notebook_folder_is_private_to_its_owner`). The loopback port answers every local account, and with sign-in off a loopback caller gets a session (`test_a_loopback_caller_gets_a_session_without_a_password`) | Accepted: sign-in off is for a computer only you use |
| T26 | Someone with the disk reads ordinary notes | 3 | The app does not encrypt the database; full-disk encryption is the answer (above) | Accepted, by decision |
| T27 | A tampered build in CI | 8 | Every action is pinned to a commit and no checkout keeps its token (`test_every_action_is_pinned_to_a_commit_sha`, `test_every_checkout_drops_its_token`); workflow-lint.yml runs zizmor | Mitigated (L-general-2) |
| T28 | A background job keeps reading a private space after its session ends, or leaves its key behind | 3 | The job borrows the grant of the session that started it, never the key: it holds that session's token in memory only, and each read asks `vault.key()` again (`acting_for`, `core/vault.py`); `sealed_files.for_background` (`core/sealed_files.py`) checks between steps, between the transcriber's lines and immediately before each commit that the session still has the private space open, so a lock, the idle timeout or a sign-out stops the job (and the idle timeout drops handed tokens as a lock does, `test_the_idle_timeout_drops_the_tokens_a_read_was_handed`), keeps nothing and removes its plain copy; during one long step a watcher looks every `WATCH_SECONDS` (2 s) and, once the door shuts, removes the plain copy at once and fails the run closed. A step cannot be stopped part-way, so the bound is stated: a lock or a sign-out does not answer until every step that has the plain copy open has ended (`sealed_files.end_readers`, owner 2026-11-29, `test_a_lock_waits_for_a_step_holding_the_plain_copy_then_removes_it`), then removes the copy, so no open handle outlives it; the idle timeout, found inside any request, never waits: the watcher removes the copy's name within 2 seconds and the step ends at its next check (`test_the_idle_timeout_never_waits_inside_a_request`); a step already running (a long whisper segment, `diarize.spans`, `diarize.label_audio`) runs to its end on what it had read before its result is dropped (`test_the_watcher_removes_the_plain_copy_during_a_long_step`, `test_the_per_segment_check_stops_the_transcriber_at_the_next_line`, `test_signing_out_mid_run_fails_it_closed`, `test_the_idle_timeout_mid_run_fails_it_closed`, `test_locking_the_space_mid_run_stops_it_keeps_nothing_and_removes_the_copy`, `test_the_borrowed_grant_ends_with_the_session`, `test_a_closed_space_stops_the_read`); the persisted job queue carries an id, never a token, so a restart reads nothing (`test_a_sealed_attachment_waits_when_no_session_handed_it_over`), and the token is in no log line, table row or queued job's arguments (`test_the_token_is_in_no_log_line_event_or_stored_job`); a token handed to a queued document read is bound to the space its file was in then, goes when the read ends however it ends, and goes when that session locks its spaces or signs out (`docreader.forget_sessions`, `test_a_job_handed_for_space_a_does_not_read_a_file_now_in_space_b`, `test_a_handed_token_is_dropped_when_the_read_fails_and_on_lock_and_sign_out`); a sealed recording in a space that is no longer private is refused with 409 before any run starts (`test_a_sealed_recording_outside_a_private_space_is_refused_up_front`), and a write the vault refused mid-run fails with the module's own locked line, never the database's words (`test_a_sealed_write_refused_is_the_modules_own_sentence`), and any other RuntimeError (a model's or library's) is a fixed sentence with its text in the log only (`test_any_other_runtime_error_is_a_fixed_sentence_and_only_logged`); a private file is never described by the AI in the background, and a private transcript is never named by the utility model there: a run that acts for a session skips the naming step and never reads its meeting note (`_keep_segments`, `test_a_private_run_is_never_named_by_the_model_nor_reads_the_meeting_note`) (T10); the door is asked again immediately before each commit (`test_a_lock_at_the_last_step_before_the_write_keeps_nothing`, `test_a_lock_between_the_voices_and_the_commit_writes_no_labels`, `test_a_door_shut_during_the_refresh_keeps_no_text`), and an error a step raises after the watcher removed its copy is the locked line (`test_a_step_that_fails_after_the_watcher_removed_the_copy_shows_the_locked_line`). Whisper and the PDF readers need a path, so a plain copy sits in the 0700 `data/tmp` while the job runs and is swept at boot | Mitigated; the plain copy while a job runs is the same accepted trade as the viewer's |
| T29 | A remote MCP client signs in with OAuth and takes more than the person gave | 7 | Everything is on the app's own port, nothing called out; public clients with PKCE S256 only, redirects https or loopback http, exact match (`test_registration_takes_only_safe_redirects_and_public_clients`, `test_authorize_refuses_a_bad_request_without_redirecting`); the grant is approved in Settings by a signed-in device, with the password every time when one is set (`test_any_signed_in_device_can_approve_with_the_password_and_no_other`, `test_approving_asks_for_the_password_every_time`); codes single use, five minutes, verifier checked (`test_a_code_is_single_use_and_needs_its_verifier`); refresh rotates and dies with a revoke (`test_deny_sends_access_denied_back_and_a_refresh_rotates`, `test_a_revoked_grant_stops_and_cannot_refresh`); only hashes stored; the Docker bridge counts as this computer only with compose's switch and RFC 1918 addresses (`test_the_docker_bridge_counts_as_this_computer_only_when_compose_says_so`). A reverse proxy on this computer makes its callers look local | Mitigated; a proxy in front is the owner's choice |

## Known gaps

What Tessellate does not protect, stated so you can plan around it:

- **The database is not encrypted by the app.** It is a plain SQLite file and
  only private notes are sealed; use full-disk encryption for the rest.
- **Daily snapshots are not sealed.** A snapshot or an unsealed backup is as
  sensitive as the database. Only a backup made from Settings can be sealed
  with a password.
- **A signed-in phone that is lost** stays signed in until its timeout; use
  Remove the device or Lock everywhere on this computer.
- **A space is not a security boundary.** A device with the password reads
  everything it is shown, every space included.
- **Model and provider tests run against a fake transport**, so how a real
  model resists a hostile note or web page (prompt injection) is unmeasured
  beyond the opt-in `evals` run.
- **No operating-system code signing.** The Windows installer carries the app's
  own update signature (`packaging/sign_release.py`, checked by the updater
  before it runs anything) but is not Authenticode-signed, so Windows
  SmartScreen warns on a first download. The Docker image is built from source,
  not published; CI checks its files but does not build or scan it.
- **The self-signed LAN certificate** protects against eavesdroppers, not
  against a device that never checked the fingerprint it was shown.

## Supported versions

This is an actively developed `0.x` project. Security fixes land on `main` and
ship in the next release. Please run the latest release, or the latest `main`.

## Reporting a vulnerability

**Please do not open a public issue for security problems.**

Report privately using GitHub's
[private vulnerability reporting](https://docs.github.com/en/code-security/security-advisories/guidance-on-reporting-and-writing-information-about-vulnerabilities/privately-reporting-a-security-vulnerability):
go to the repository's **Security** tab, then **Report a vulnerability**.

When you report, please include:

- what the issue is and where in the code it lives, if you know;
- steps to reproduce; and
- the impact you think it has.

You will get an acknowledgement, and we will work with you on a fix and a
disclosure timeline. Thank you for helping keep Tessellate safe.

## Known gaps

What is not covered, so nobody has to find out the hard way:

- The database and an unsealed backup are plain files; only private notes are
  encrypted by the app. Use full-disk encryption (above).
- A space is not a security boundary. Anyone who can reach the app can read
  every space.
- Every test of a model or provider runs against a fake transport, so how a
  real model resists a hostile note or web page (prompt injection) is
  unmeasured beyond the opt-in `evals` run.
- The Docker image is checked as text and by hadolint in CI, but CI does not
  build or scan it.
- The self-signed LAN certificate protects against eavesdroppers, not against a
  device that never checked the fingerprint it was shown.

## Scope notes

The app is single-user and local, so multi-tenant data leaks do not apply. Web
threats still do, because a page open in another browser tab can send requests to
`localhost`. A **space** is a way to organise notes, not a security boundary: the
app narrows what a request sees by the `X-Workspace-ID` header the page sends, so
anyone who can reach the app can read every space, and a private note's protection
is its key, not the space it sits in. The areas most worth scrutiny are:

- the unlock and sign-in flow, sessions, and the wait after wrong passwords;
- the origin and Host checks, the Content-Security-Policy, and the cross-site
  protections that stop another tab or a DNS-rebinding page reaching the app;
- LAN mode: the switch, the self-signed certificate and what a device on the
  network can reach;
- private notes: the key handling, and anything that could leave their words
  readable in a backup, the search index or a saved answer;
- file upload handling and how attachments are served;
- the opt-in web paths (web search, the reader view, page clipping), their
  address checks, and text from outside reaching the agent;
- anything that could let the agent's tools act without the required
  confirmation;
- the MCP tool server (`docs/MCP.md`): its per-notebook token, and the switch
  that lets an outside client change notes (off by default);
- the installers for optional packages and the update path, which download and run
  code.
