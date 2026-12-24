## NovelForge 2.3.0

A calmer monochrome workspace and responsive Binder/Inspector views give the actual manuscript more room, especially on laptops. New novels open directly into their first scene. The app protects external Word edits, keeps dirty text when a save fails, and preserves displaced versions when restoring snapshots or recovering a session.

### Windows executable
- **NovelForge-2.3.0-Windows-x64.exe** — standalone portable native desktop program; put it in a writable folder and double-click. No Python installation is required.
- **NovelForge-2.3.0-Windows-x64.zip** — the same executable with portable instructions and license.
- **SHA256SUMS.txt** — SHA-256 hashes of the exact tested binaries.
- Source ZIP remains available for Python-based installs.

The Windows build runs the full native test suite, launches the packaged EXE against isolated synthetic novels, verifies actual Word document preservation and backup, and publishes the same validated artifact. The executable is unsigned; Windows may show an unfamiliar-publisher warning. Check the release checksum before opening.

### Upgrading
Close the app and back up your novel folders. Existing source and portable installations keep their own Projects directory, settings and recovery journal. For a portable upgrade, replace only the EXE in the existing writable folder; keep your manuscripts and settings. Do not copy the executable into a protected folder or move projects without their accompanying manifest.

No cloud account, no AI, no telemetry. All writing stays in local Word documents.
