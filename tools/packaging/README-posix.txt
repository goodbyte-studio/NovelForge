NovelForge native macOS and Linux desktop packages

Linux: extract the .tar.gz into a writable folder and run NovelForge/NovelForge.
Built against Ubuntu 22.04 x86_64 and system libraries; older distributions and
other architectures are not verified. No Python installation is required.
The bundled executable needs a working graphical desktop.

Mac: extract the archive using Archive Utility. The .app was prepared for its
listed CPU architecture and tested on that GitHub runner. It is not developer
signed/notarized, not an App Store distribution, and may be blocked by macOS.
Do not disable macOS security protections. A signed/notarized release requires
the maintainer to obtain and configure Apple distribution credentials.

Frozen builds store Projects and preferences in:
macOS: ~/Library/Application Support/NovelForge/
Linux: $XDG_DATA_HOME/NovelForge/ or ~/.local/share/NovelForge/

Your actual project remains a folder containing project.json and Word documents.
Move or copy the entire project folder (with backups) and choose that folder using File > Open Novel in
NovelForge. Relative Windows paths are understood on Mac/Linux; absolute paths
pointing to an unavailable Windows drive will not work and must be relinked.
Existing source checkout and Windows portable paths are unchanged. Explicit
NOVELFORGE_PROJECTS and NOVELFORGE_SETTINGS overrides remain supported.

Help > Check for Updates can download the matching verified release archive to
a folder you select. It does not unpack, install or restart the application.
Close the app, extract the new package, and test the new app before deleting
the previous one. Preserve the same user data folder and OS security settings.

The app is offline by design. This package does not include account,
cloud storage, signing credentials or any personal project.
