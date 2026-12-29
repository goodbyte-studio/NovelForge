# NovelForge user guide

A practical manual for NovelForge 2.5: install the desktop app, start a novel, plan the story, write scenes, protect your work, and export a manuscript. No account, cloud service or AI setup is required. The desktop menus described here are those of 2.5. Screenshots are actual native Windows captures of a synthetic novel from the integrated 2.5.0 review build; screen dimensions, theme and later builds may change their appearance.

## Quick start

1. Download the correct native package from the [official download page](https://goodbyte-studio.github.io/NovelForge/download/).
2. Open NovelForge. Choose **Start a new novel** (or **File → New Novel...**).
3. Enter a title, optional author and genre, story structure, target word count, daily target and optional deadline. Choose a writable project location and confirm. A project folder and a starter binder are created.
4. The opening scene is selected when a novel is created; type in the editor. Expand **Manuscript → Chapter One → Opening Scene** in the binder if needed.
5. Press `Ctrl+S` to save. Use **File → Open Project Folder** to see the actual Word documents. Choose **File → Back Up Now** before making structural changes.

The binder is your book's navigation, the middle pane is its workspace, and the optional inspector shows scene metadata, synopsis and links. Select a scene to write; select a reference sheet to read its filled fields. Use **View → Toggle Binder** and **View → Toggle Inspector** to make more room.

![NovelForge manuscript workspace showing the chapter binder, scene editor and writing page.](../site/assets/guide/editor.png)

*Figure 1. Actual 2.5.0 Windows desktop capture with a synthetic example novel.*

![Native first-run welcome screen with Start a new novel and Open an existing novel buttons.](../site/assets/guide/welcome.png)

### Optional startup tour

In 2.5, a fresh launch offers a six-page introduction. Use **Next** and **Previous** to browse it, **Skip** to dismiss it, or **Start writing** on the final page. Escape or closing the guide also dismisses it. Existing projects open as usual. You can replay the tour through **Help → Startup Guide** whenever you want.

![Native Windows startup guide opening page with navigation controls.](../site/assets/guide/startup-tour.png)

*Actual 2.5.0 native Windows review capture.*

![Native Windows startup guide planning page showing the planning commands.](../site/assets/guide/startup-plan.png)

## Install and launch

### Windows x64

- Download the portable Windows EXE, or extract the Windows ZIP into a folder where you have write access, such as Documents/NovelForge.
- Launch the executable. The ZIP's executable is named NovelForge.exe; a standalone release EXE includes its version in the filename. No separate Python installation is required.
- The program is unsigned. Verify the SHA-256 value against the official release checksum before opening a downloaded file. Do not disable Windows security protections. If your organisation blocks unsigned applications, contact its administrator.

### macOS

- For macOS 15, choose the arm64 ZIP for Apple Silicon or the x64 ZIP for Intel. Check **About This Mac** if you are not sure.
- Extract the archive with Archive Utility and open NovelForge.app. The native package contains its runtime.
- The app is not Apple Developer-signed or notarized and macOS may block it; do not turn off macOS security protections. If it cannot be opened, use a trusted source installation appropriate to your system or wait for a signed release.

### Linux

- Download the Linux x64 Ubuntu 22.04 archive. Extract it to a writable directory and run NovelForge/NovelForge on a graphical desktop.
- The package was built against Ubuntu 22.04 system libraries; older distributions and other architectures are not verified. There is no need to install Python separately for this package.

For developers or people who prefer a source installation, see the [source requirements](https://github.com/goodbyte-studio/NovelForge#requirements). The source version needs Python 3.13+, Tkinter, python-docx and Pillow.

## Your project and files

A novel is a folder, not an inaccessible database. It contains `project.json` for the binder order and planning links, numbered folders for scenes, references and notes, and additional folders such as `_Compiled`, `_Drafts`, `_Snapshots`, `_Backups` and `_Trash` when used.

- Windows portable: Projects and preferences are normally beside the EXE.
- Packaged macOS: `~/Library/Application Support/NovelForge/`.
- Packaged Linux: `$XDG_DATA_HOME/NovelForge/` or `~/.local/share/NovelForge/`.
- A custom project location chosen during creation can be elsewhere. **File → Open Project Folder** opens the active novel's real location.

To reopen a novel, choose **File → Open Novel...** and select the existing project folder containing project.json. **File → Open Recent** lists recent projects. To move a project, close NovelForge and Word, copy the entire folder (including backups), then open the copy and verify it with F4. Do not move individual scene files by hand to rearrange the binder. Relative document paths are portable; a link to a missing absolute Windows drive may need relinking on another system.

## Write and organise scenes

1. Select a chapter and choose **Add → Scene**, or right-click a chapter and select **Add Scene**. Name the scene. Choose **Add → Chapter** when you need another chapter.
2. Select the scene. Write prose in the middle pane. Open the inspector to record synopsis, status, POV, story date, location and relevant entities, along with goal/conflict/disaster or reaction/dilemma/decision.
3. Save with `Ctrl+S`; autosave also runs after the configured period of inactivity and when switching away. Wait for a successful save before closing or moving the project.
4. Right-click the scene to **Rename...**, **Move Up**, **Move Down** or **Move to Chapter...**. Use the binder or corkboard to rearrange your story instead of manually moving files in Explorer/Finder.
5. Use **View → Distraction Free (hide side panes)** (F12) for writing, F11 to dim other paragraphs, or **Ghost Mode (hide what you type)** to draft without watching the prose. Turn Ghost Mode off to read it again.

![Actual 2.5.0 Windows capture of a scene inspector next to manuscript text and the chapter binder.](../site/assets/guide/inspector.png)

*Figure 2. Actual 2.5.0 Windows capture illustrating scene metadata and the writing area.*

### Work in Microsoft Word

Right-click a scene and choose **Open in Word**, or double-click a supported document in the binder. Save and close it in your external DOCX editor before continuing to edit the same scene in NovelForge. Use **File → Reload from Word** (F2) to refresh. If Word changes the on-disk document while NovelForge has unsaved prose, NovelForge refuses the conflicting overwrite: use **File → Save Unsaved Prose Copy...** to keep your text independently, then reconcile the two versions in Word. Do not force a conflicting write.

The built-in editor is for straightforward manuscript prose. A DOCX containing complex formatting, tables, embedded objects or unsupported structures may open read-only to preserve those contents. Edit such a file in Word. The original source DOCX is distinct from a compiled manuscript, whose output formatting is deliberately normalised.

### Search and revision

![Native Find in Project window with search input and results list.](../site/assets/guide/search.png)

- Choose **Edit → Find in Project...** (`Ctrl+F`), type at least two characters, and press **Find**. Select a row and choose **Open selected result**, double-click or press Enter. Results include their chapter/type context.
- Use **Edit → Find and Replace...** for deliberate edits; choose the Look in scopes, set Whole words only and Match case as needed, then click Preview. Review the results before Replace All. Back up first. Complex read-only Word documents should be edited externally.
- Typing undo is `Ctrl+Z` while the editor has focus. **Edit → Undo** or `Ctrl+Alt+Z` undoes a structural project change. **Edit → Redo** restores an undone change where available.
- Right-click a scene → **Drafts...** for a deliberate alternate version. Name the alternate and switch drafts as needed. Compile and search use the currently active draft. A missing or unreadable alternate is not replaced with blank prose; inactive alternates deleted here go to project Trash.
- Right-click a scene → **Versions...** for saved historical versions rather than alternate drafts. Check the timestamp and restore only after reviewing the version you need.

## Plan your novel

### Outline and corkboard

Choose **Planning → Outline & Beats...** (`Ctrl+L`). Select your desired framework in the outline or **Planning → Story Structure**. Nine frameworks are available: Three-Act, Save the Cat, Snowflake, Seven-Point, Story Circle, Hero's Journey, Romancing the Beat, Mystery/Crime and Freytag. Fill in the beats; target-word markers are suggestions. Switching frameworks preserves their separately stored answers.

![Actual 2.5.0 Windows capture of the outline window with framework beats and answers.](../site/assets/guide/outline.png)

*Figure 3. Actual 2.5.0 Windows capture of the outline workspace.*

Open **Planning → Corkboard...** (`Ctrl+K`) for scene index cards grouped by chapter. Drag a card onto another to reorder, or onto a chapter heading to move it. Double-click a card to edit scene information. Check the resulting binder order before compiling.

![Actual 2.5.0 application screenshot of the corkboard displaying colour-coded scene cards by chapter.](../site/assets/guide/corkboard.png)

*Figure 4. Actual 2.5.0 Windows capture of the scene corkboard.*

### Ideas, timeline and structure

- **Planning → Idea Inbox...** (`Ctrl+I`): capture an idea, then select it to inspect suggested links. File it against a scene or character, create a research note, or keep it in the inbox until ready. Suggestions are local word matching, not AI.
- **Planning → Timeline...** (`Ctrl+T`): add an event with name, story date and description. Dates are free text, and numeric portions help sort events; be consistent with invented calendars and check the sequence.
- **Planning → Chapter Map...** (`Ctrl+Shift+M`): select a saved map, then move through the chapter slider to inspect estimated character locations, routes, mentioned places and untouched map pins.
- In a scene inspector, write a goal, conflict and disaster for action scenes, or a reaction, dilemma and decision for sequel scenes. F8 (Scene Craft Check) flags missing fields or possible value-shift issues. Treat these as prompts, not writing rules.

![Native Timeline window for story events.](../site/assets/guide/timeline.png)

## Build characters and a story world

Choose **Add** and select a Character, Location, Item, Faction or Plot Thread. Give it a distinct title. The app creates a real, structured DOCX reference sheet. Open the sheet in Word, fill in the fields that matter, and save. Return to NovelForge and reload to see the populated fields. Use **Tools → Rebuild This Sheet from Template** to add supported template fields without deliberately clearing your original entries; back up before modifying a complex external sheet.

The character template includes identity, appearance, motivation, relationships, arc and the Ghost/Lie/Truth/Want/Need framework. You do not have to complete every box.

![Actual 2.5.0 Windows capture of a character reference sheet with field-value sections.](../site/assets/guide/character.png)

*Figure 5. Actual 2.5.0 Windows capture of reference sheets.*

Use **Add → Research Note** or **Add → Note** for source details, observations and ideas. Right-click the research note and choose **Link to scenes and characters...** so it appears in contextual planning views. Use the existing numbered World Bible and Publishing folders for background and publication preparation.

## Story graph and continuity

- Open **Planning → Story Graph...** (`Ctrl+G`) to inspect relationships between scenes and entities. It uses manually linked entities and local name matching in actual scene text.
- **Planning → Character Relationships...** and **Relationship Timeline...** show co-occurrence across the manuscript. A match does not prove a relationship; inspect the prose.
- **Planning → Ask Your Story...** recognises certain question patterns, such as where a character first appears. It falls back to search for other input. It is not a generative chatbot and cannot infer every plot detail.
- **Tools → Continuity Check** (F10) highlights potential chronology, missing links, dropped plot threads and naming problems. Deliberate flashbacks or similar names may be valid; review findings rather than rewriting blindly.
- Before deleting a scene, use **Tools → What Depends on This Scene?** to inspect associations and possible later dependencies.
- **Manuscript → Write Story Bible** creates a DOCX reference assembled from your current project. Regenerate it after substantial changes; it is not a continuously updating file.

![Actual 2.5.0 Windows capture of the story graph with entity and scene relationships.](../site/assets/guide/storygraph.png)

*Figure 6. Actual 2.5.0 Windows capture of the story graph.*

## Create an illustrated fantasy map

1. In 2.5.1, select **Maps** in the binder, then **Open Map Maker**; the folder shows the saved map count. You can also choose **Planning → Map Maker...** (`Ctrl+M`). Select a map or create one inside the current project. Saved map renames change the display title without removing the original file.
2. For a quick world, use **Surprise Me**. Use **Generate...** instead when you want to choose the preset, size, seed and counts. A seed helps reproduce generated results. Keep the saved map itself for subsequent hand edits.
3. Use the tool rail and palette: Select for editing, Draw terrain for shapes and lines, Freehand for an organic outline, Pin for a settlement or landmark, Label for names, Erase for removal and Pan for navigation. Select the terrain, pin type and active layer before drawing.
4. For a coast, choose Freehand and Land/coast, then draw a closed landmass. Use a mountain-range or river line for linear features. Add location pins, edit their names and use layers to keep geography and borders separate.
5. To attach a worldbuilding reference, right-click a suitable pin and choose the Location sheet linking command. Select an existing location. Save the map and, if appropriate, reopen it to verify your edits.
6. Use **Export** for PNG, SVG or Word. Choose the format appropriate to your needs: PNG for ordinary sharing, SVG for scalable artwork, DOCX for the reference sheet with an image and legend. Verify the output independently.

![Actual 2.5.0 Windows image showing the map canvas, tools, terrain palette and properties.](../site/assets/guide/map.png)

*Figure 7. Actual 2.5.0 application screenshot of the map maker; control placement varies with window size.*

See the [map maker overview](https://goodbyte-studio.github.io/NovelForge/map-maker/) for the different terrain, styles and pins. **Planning → Place Name Generator** generates name suggestions. Maps are procedural and hand-editable; they are not generated by an AI service.

## Revise and measure progress

- **Tools → Spelling and Grammar** and the live underlines help notice local issues; false positives and invented-world language are expected. Use your judgement.
- F7 shows diagnostics for the chosen scene. The Tools menu also supports chapter and whole-book diagnostics, plus Word Frequency.
- Write `[check tide timing]` while drafting rather than breaking your flow. **Tools → Sweep [Fix Later] Tags** gathers bracket tags for later revision.
- F6 starts a timed writing sprint. Set the duration in Preferences.
- F9 opens the statistics dashboard for word targets, progress, pace and streaks. Added words and net word change are separate measures of a revision day.
- F4 (**Tools → Verify This Project**) checks for missing documents, invalid links and other data problems. Fix missing-file and broken-link errors before publishing; warnings about story craft are suggestions.

## Import and compile your manuscript

### Import existing writing

Make a copy of the source DOCX files. With a NovelForge project open, create or identify the chapter folders under 00 Manuscript. Copy the existing scene documents into the appropriate project folders and choose **Manuscript → Import Loose .docx Files**. Review binder order, names, word counts and available previews. Back up before importing; do not overwrite an existing scene file with another document of the same name. Other formats need conversion to DOCX first.

### Export a readable manuscript

1. Save all scenes and run F4. Resolve any missing/unreadable source files first.
2. Choose **Manuscript → Compile Manuscript...** (F5) and review the options, including formatting and the selection of scenes, where available. Choose your intended working-draft or standard submission output.
3. Compile. The normal output is a separate DOCX in the project's _Compiled folder. It does not replace individual source scenes.
4. Use **Manuscript → Open Compiled Manuscript** and check the finished document in Word. Verify title page, chapters, scene separators, page breaks and any formatting that matters. If you included a table of contents, update its field in Word.
5. Subsequent **Quick Compile (last settings)** (`Shift+F5`) uses the recorded options. You can also choose **Export Plain Text**, **Export Treatment (synopses)**, **Write Outline.docx** or **Write Reverse Outline**.

Compilation creates a normalised manuscript, not an exact design-preserving merger of all DOCX files. It preserves supported bold, italic and visible hyperlink text, but not arbitrary complex Word layout, embedded media or every styling feature. For those, preserve the source documents and assemble or finish the layout in Word. Compilation and plain-text export stop rather than silently omit an included missing/unreadable scene; always check the completed output.

## Back up and recover work

### Make independent copies

- Press `Ctrl+B` or choose **File → Back Up Now**. The app creates and verifies a project ZIP. If an included file is missing, locked or changing, it refuses an incomplete backup and retains earlier backups.
- Choose **File → Backups & Restore...**. Select a backup, click **Verify**, and use **Restore to new folder...** to recover into an empty folder. Open that new folder as a separate novel and check it before replacing anything.
- Backups stored inside your novel do not protect against a failed disk. Periodically copy the verified archive or complete project to another drive that you control. Keep the folder with its project.json and all numbered folders.
- **File → Preferences...** controls backup on open/close, backup retention, snapshot on save and snapshot retention. Do not rely only on the automatically retained copies.

### Restore a previous scene or undo deletion

Right-click a scene → **Versions...** to inspect and restore a per-document snapshot. Make a backup before major restores. **File → Open Project Trash** opens files moved into _Trash when deletion included the documents. Use **Edit → Undo** for a recent structural removal; do not manually empty _Trash until you have verified every required document is backed up. Untracked loose files and independent backups should not be discarded as part of tidying.

### After a crash or a failed save

On a normal close the session is saved. If interrupted, the crash journal may offer unsaved prose on the next launch; compare the recovered and disk versions before accepting. Recovery is optional, and the app refuses to overwrite a disk document whose revision changed since the recovery offer. If the conflict remains, preserve the separate recovered text and reconcile in your DOCX editor.

If a save fails because of a lock, disk or external-change conflict, leave the editor open. Use **File → Save Unsaved Prose Copy...** to store a separate text file, close the conflicting Word document or fix storage issues, and retry only when safe. Never assume an error means your unsaved text is already on disk.

## Preferences and updates

The app starts maximized, including when an older preference recorded a small window. You can restore it with the standard window controls. Open **File → Project Settings...** for the current novel's metadata and target. **File → Preferences...** controls editor font and size, theme, autosave delay, typewriter mode, live underlines, new-book targets, sprint duration, map unsaved-change prompt, manuscript formatting and safety retention. **View → Theme**, Bigger Text and Smaller Text provide quick adjustments.

![Native Preferences window with Editor, Checking as you write and other settings.](../site/assets/guide/preferences.png)

Choose **Help → Check for Updates...** to check the official GitHub release. This is optional and requires a network connection; normal writing is offline.

- Windows portable: a supported newer release can be downloaded and verified before you confirm the update. Save your work, make a backup, follow the updater prompt to close/restart, and keep the previous executable until the new one works. It updates the executable rather than intentionally moving manuscripts or settings. If the updater cannot proceed, use the verified official portable EXE with the old application closed; keep the existing Projects and settings folders/files.
- Packaged macOS and Linux: the update control can download the matching verified archive to a selected folder. It does not install or restart. Close the old app, extract the new package and test it before deleting the previous copy. Keep the user-data folder intact.
- For source installations or unsupported packages, the official release page provides the download instructions. Do not install an archive for the wrong CPU or disable platform security.

## Keyboard shortcuts

The command palette (`Ctrl+Shift+P`) and **Help → Keyboard Shortcuts** show the supported commands. Main shortcuts:

- `Ctrl+Shift+N` New novel; `Ctrl+O` Open novel; `Ctrl+S` Save; `Ctrl+B` Back up.
- `Ctrl+Shift+C` Add chapter; `Ctrl+N` Add scene; `Ctrl+F` Find in project.
- `Ctrl+L` Outline; `Ctrl+K` Corkboard; `Ctrl+T` Timeline; `Ctrl+G` Story graph; `Ctrl+I` Idea inbox; `Ctrl+M` Map maker; `Ctrl+Shift+M` Chapter map.
- F2 Reload from Word; F4 Verify project; F5 Compile; `Shift+F5` Quick compile; F6 Sprint; F7 Diagnose scene; F8 Scene craft check; F9 Statistics; F10 Continuity check; F11 Focus mode; F12 Distraction free.
- `Ctrl+=` Bigger text; `Ctrl+-` Smaller text. The current displayed menu shortcut is authoritative; OS-level function-key behaviour can differ.

## Troubleshooting

- App won't launch: confirm OS/architecture, extract the complete archive, check the official checksum and follow platform security guidance. For a source install, check Python, Tkinter and dependencies. Do not run an unverified executable.
- Cannot find my novel: choose File → Open Novel... and select the folder with project.json. Check your chosen custom location. Do not create a replacement over the existing project.
- Document missing or locked: close it in Word; let cloud-sync clients finish first if you chose a synced folder. F4 and **Tools → Check for Missing Files** help identify the problem. Recover from a known-good backup if needed.
- Editor is read-only: the DOCX may contain complex formatting that the built-in editor protects. Open it in Word; do not convert or overwrite the original blindly.
- Editor looks cramped: toggle the binder or inspector off, use F12, choose a comfortable font size in Preferences, or maximize the app. Check OS display settings if the window is unexpectedly clipped.
- Update check unavailable: keep writing in the currently installed release. Check network availability and the official release page later. An update failure is not a reason to delete project data.
- Output differs from Word: compile is a normalised manuscript generator. Preserve original DOCX documents and make final layout changes in Word.
- Report an issue: visit the [official issue tracker](https://github.com/goodbyte-studio/NovelForge/issues). Include the app version from Help → About NovelForge, OS/architecture, steps to reproduce and the exact error text. Use a synthetic example and do not upload private manuscripts, credentials, file paths with personal information, or settings.

For additional context, read the [features overview](https://goodbyte-studio.github.io/NovelForge/features/), [FAQ](https://goodbyte-studio.github.io/NovelForge/faq/) and [release notes](https://github.com/goodbyte-studio/NovelForge/releases).
