# Desktop update safety
Open **Help → Check for Updates**. This is a manual check, not background telemetry.
It asks GitHub for the latest stable release of this exact official repository,
without an API token or account. No manuscript, path, preferences or identifiers
are uploaded. Standard HTTPS requests expose the normal network metadata.

If a newer stable version exists, the app asks before downloading the exact
`NovelForge-<version>-Windows-x64.exe` and `SHA256SUMS.txt`. It accepts HTTPS
redirects only to the official GitHub release or documented GitHub asset hosts,
verifies the exact SHA-256 record and Windows x64 PE header, and asks again before
saving, replacing the executable and restarting. No ZIP is extracted and no
installer is launched. The existing portable EXE is the only installed file
that is replaced.

The updater refuses to close the editor if saving its changes fails. A copy of
the running, trusted executable starts as a helper, waits for the app to exit,
verifies the official release checksum again, then atomically replaces the
original EXE on the same volume. If replacement or immediate restart fails it
restores the original bytes where possible and attempts to restart the old app.
The prior binary remains as `previous.exe` in the private hidden
`.novelforge-update-*` folder after success, for manual recovery. Do not delete
that folder while updating. This is not a full health check for later UI errors.

Your existing `Projects` folder, `novelforge-settings.json`, project DOCX,
backups and external file locations are not migrated or replaced. Normal
save/optional backup runs before closing. If another process has locked the
executable, the helper times out rather than deleting it. Source checkouts and unsupported platforms provide the official release page/manual instructions.
Packaged macOS and Linux builds select the matching official archive, ask before
download and destination selection, verify its published SHA-256, and save it
without overwriting any existing file. They do not unpack, replace or restart
the app. Close the old app before manually extracting/opening the new one;
retain it until the new app is checked. Existing project/settings locations
remain unchanged. Mac packages are not Developer-signed/notarized.

SHA-256 verifies integrity against the official release over HTTPS; it is not
an independent digital signature or proof that the binary is Authenticode-signed.
Windows SmartScreen may still warn about unsigned binaries. No silent trust
bypass or elevation is attempted.

## Acceptance before claiming one-click update works
- Unit tests exercise native filesystem replacement (synthetic non-executable
  PE fixtures), checksum/tamper refusal, and rollback with a mocked restart.
- The first version of the updater must be included in a tested portable EXE.
  A second real, newer official release is necessary to exercise the real
  old-EXE → helper → new-EXE transition using the exact downloadable assets.
  On a disposable Windows test install, write a synthetic DOCX manuscript
  and settings, update from the older release, confirm the title/version
  changes and those file contents remain intact, then exercise an invalid
  checksum and a blocked replacement. Do not target a user's real folder.
- The exact published Windows v2.4.0 to v2.5.0 transition passed the real
  updater gate in [CI 51694831145](https://github.com/goodbyte-studio/NovelForge/actions/runs/51694831145),
  preserving synthetic manuscript and settings. The v2.5.0 native package,
  helper and rollback review separately passed [CI 51693357813](https://github.com/goodbyte-studio/NovelForge/actions/runs/51693357813).
- The exact official Windows v2.5.0 to v2.5.1 transition passed the native
  [public updater acceptance test 52464184282](https://github.com/goodbyte-studio/NovelForge/actions/runs/52464184282).
  The test used the published older EXE, the real official HTTPS release and
  checksum, both consent dialogs, the frozen replacement helper and restart.
  The synthetic DOCX manuscript and settings remained unchanged; the previous
  executable was retained. This is a CI test, not a test on every physical PC.
- Future releases require their own exact-package acceptance. The Windows
  builds are unsigned, and macOS packages are not notarized.
