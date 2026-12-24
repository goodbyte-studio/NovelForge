# Desktop workbench direction

This is a design benchmark, not a claim of feature parity. We reviewed official product documentation for 30 tools, plus a small set of public user discussions. The transferable ideas below are patterns, not copies of any competitor's interface. NovelForge remains a local Tkinter application with the actual manuscript in Word documents; there is no account, required AI, or web rewrite.

## Novelist tools

| Tool and official source | Transferable pattern |
| --- | --- |
| [Scrivener](https://www.literatureandlatte.com/scrivener/overview) | Stable binder and optional inspector |
| [yWriter](https://www.spacejock.com/yWriterHelpAbout.html) | Scene-first organization with lightweight metadata |
| [Dabble](https://www.dabblewriter.com/features) | Easy navigation between prose and plot |
| [Plottr](https://plottr.com/features/) | Visual chronology and plot threads |
| [Campfire](https://www.campfirewriting.com/write) | Linked world and character records |
| [LivingWriter](https://livingwriter.com/product) | Chapter organization and story context |
| [NovelPad](https://novelpad.co/features) | Multiple scene views without duplicating prose |
| [Atticus](https://www.atticus.io/tutorial/how-to-format-your-book-with-atticus/) | Separate manuscript writing from publication design |
| [Ulysses](https://help.ulysses.app/567894-sheets-groups) | Compact hierarchy and focus |
| [Storyist](https://storyist.com/) | Manuscript and research side by side |
| [Bibisco](https://bibisco.com/writing-software-bibisco-overview/) | Character, time and POV review |
| [Manuskript](https://www.theologeek.ch/manuskript/) | Structured planning without cloud dependency |
| [Wavemaker](https://wavemaker.co.uk/) | Switchable planning boards |
| [Novlr](https://www.novlr.org/writing-studio) | Writing goals and clear composition space |
| [Novel Factory](https://www.novel-software.com/knowledge-base/an-overview-of-the-sections/) | Guided story development |

## Adjacent writing and knowledge tools

| Tool and official source | Transferable pattern |
| --- | --- |
| [Obsidian](https://obsidian.md/help/plugins/quick-switcher) | Keyboard-first fuzzy navigation, local files |
| [Notion](https://www.notion.com/help/intro-to-databases) | Typed records and alternate views; avoid setup burden |
| [Microsoft Word](https://support.microsoft.com/en-gb/word/use-the-navigation-pane-in-word) | Heading navigation and DOCX ownership |
| [Google Docs](https://support.google.com/docs/answer/190843) | Version history and review, not direct disk dependence |
| [iA Writer](https://ia.net/writer/support/editor/focus-mode?platform=windows) | Distraction-free typography |
| [Bear](https://bear.app/faq/export-your-notes/) | Portable notes and minimal controls |
| [Craft](https://support.craft.do/en/introduction/shortcuts) | Consistent keyboard shortcuts |
| [Joplin](https://joplinapp.org/help/apps/import_export/) | Research notes and portable backups |
| [Logseq](https://docs.logseq.com/) | Contextual links for notes, not mandatory prose blocks |
| [Anytype](https://github.com/anyproto/docs) | Predefined linked entities |
| [Capacities](https://docs.capacities.io/reference/backlinks) | Contextual backlinks |
| [Milanote](https://milanote.com/product/storyboarding) | Flexible scene boards |
| [ProWritingAid](https://help.prowritingaid.com/readability-analyzer) | Advisory prose diagnostics, never automatic rewriting |
| [Grammarly](https://support.grammarly.com/hc/en-us/articles/360003474732-Grammarly-Editor-user-guide) | Accept/dismiss suggestions and project vocabulary |
| [Reedsy Studio](https://reedsy.com/studio/write-a-book/) | Clean manuscript-first workflow |

## Qualitative review themes

These are individual public anecdotes, not representative survey results. A [Scrivener backup discussion](https://www.reddit.com/r/scrivener/comments/1woav34/psa_check_scrivener_backup_setting_before_you/) reinforces the value of independent backups and visible recovery. A [Scrivener feature discussion](https://www.reddit.com/r/scrivener/comments/1wusrpv/what_features_would_you_like_in_scrivener_to_make/) illustrates the tension between flexibility and complexity. [Atticus user discussions](https://www.reddit.com/r/selfpublish/comments/1vziygy/is_atticus_always_this_bad/) contain mixed reports about saving and reusable formatting; see them as reasons to test recovery, not as proof of product-wide failures. [Fiction writing feedback](https://www.reddit.com/r/selfpublish/comments/1ox3e8d) describes stylistic false positives from grammar checkers: keep checks advisory and let the author decide.

## Applied in this pass

- Newly installed applications start in a neutral monochrome theme: plain black/white/gray, modest corners, readable contrast. Existing saved themes remain selectable and unchanged. Semantic status cues and maps keep their meaningful visual language.
- A narrower manuscript binder and inspector give the writing surface first claim on space. Both side panes can be independently hidden on a wide display; narrow windows show one side pane at a time. Distraction-free mode restores the previous pane arrangement.
- The command palette, menus, writing tools and DOCX storage stay intact. Creation leads to the first scene rather than an optional folder-view modal.
- Safety first: a failed save blocks a scene switch, false autosave success is removed, external DOCX changes are protected by revision checks; independent copies and atomic snapshot restore keep previous versions.
- Future: improved story context and clear revision comparisons, searchable links and project switching, simplification of dashboard/inspector and map-label decluttering. These are candidates, not shipped features.

Reference design guidance: [Impeccable](https://github.com/pbakaus/impeccable), [Hallmark](https://github.com/Nutlope/hallmark), [Anthropic frontend-design](https://github.com/anthropics/skills/tree/main/skills/frontend-design), [Ponytail](https://github.com/DietrichGebert/ponytail). Use text principles (clear hierarchy, purpose-driven controls, small tested changes and no needless dependencies). Do not run unreviewed engines or lifecycle hooks.
