## NovelForge 2.5.1

A focused map reliability and writing-flow maintenance release, with no changes to the project schema.

### Maps and writing

- A saved map keeps its original filename and ID when its displayed name changes, removing the risk of losing the old file before a rename is saved. Conflicting sanitized or case-insensitive names and duplicate map IDs are refused instead of overwriting other maps.
- A failed save keeps the original map open and marked unsaved; a failed deletion is reported rather than pretending the file was removed. Closing after a failed save is refused.
- The Maps binder group now displays its map count and offers direct **Open Map Maker** and **Show Folder** actions, with contextual help even when no map has been saved. Existing map entries still open their exact saved map.
- An actual isolated Windows writing workflow exercises a new chapter and scene, original fictional prose, navigation to Maps, the Map Maker and exact map, DOCX compilation, plain-text export, and reopening the scene. No personal manuscript data is used.

### Native desktop packages

- Windows x64 EXE / ZIP: portable, unsigned, no separate Python needed. The checksum-verified updater retains the prior binary and asks before replacing it.
- macOS 15 Apple Silicon / Intel: separate native GUI bundles, not Apple Developer-signed or notarized. Installation is manual.
- Ubuntu 22.04 x64: bundled native application archive.
- SHA256SUMS.txt: checksums for all five exact tested downloadable binaries.

Changes are local, require no account or cloud service, and preserve existing Word documents/project structure. Keep a separate backup before installing an update. Do not disable OS security protections.

[Illustrated user guide](https://goodbyte-studio.github.io/NovelForge/guide/) · [Download page](https://goodbyte-studio.github.io/NovelForge/download/)
