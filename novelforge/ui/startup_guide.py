"""A short, optional tour. No project or external resources are required."""

from __future__ import annotations

import tkinter as tk
from dataclasses import dataclass
from tkinter import ttk

from ..config import settings
from . import styling
from .widgets import center_window

GUIDE_VERSION = 1
GUIDE_KEY = "startup_guide_seen_version"


@dataclass(frozen=True)
class Step:
    section: str
    title: str
    lead: str
    actions: tuple[tuple[str, str], ...]


STEPS = (
    Step("01  /  YOUR WORKSPACE", "A place for your next novel.",
         "NovelForge keeps your writing and planning together, on this computer. "
         "Your manuscript scenes are real Word documents. No account is required.",
         (("Start fresh", "File > New Novel opens the project setup."),
          ("Return to a book", "File > Open Novel opens an existing NovelForge project."))),
    Step("02  /  THE BINDER", "Build the book, one scene at a time.",
         "Use the left-hand binder to navigate chapters, scenes and reference material. "
         "Select a scene to write in the centre; use the inspector to see its details.",
         (("Add chapters", "Add > Chapter  (Ctrl+Shift+C)"),
          ("Add scenes", "Add > Scene  (Ctrl+N)  •  Ctrl+S saves your changes."))),
    Step("03  /  PLAN & BUILD", "Give your story a world.",
         "You can plan before you write, or discover the story as you go. The Planning "
         "menu keeps the larger picture close at hand.",
         (("Plan the story", "Planning > Outline & Beats, Corkboard, Timeline or Idea Inbox."),
          ("Build your world", "Add characters and locations; Planning > Map Maker and Story Graph connect your ideas."))),
    Step("04  /  THE EDITOR", "Make space for the words.",
         "Write in the centre pane. Use the offline writing checks for suggestions; "
         "you choose which changes to make.",
         (("Find your focus", "View > Distraction Free (F12) hides the side panes."),
          ("Find and refine", "Edit > Find in Project (Ctrl+F) or Find and Replace (Ctrl+H); Tools > Spelling and Grammar."))),
    Step("05  /  KEEP IT SAFE", "Protect the work. Share the book.",
         "Autosave helps preserve your current work. Make deliberate backups before "
         "major revisions, and keep them somewhere safe.",
         (("Back up and restore", "File > Back Up Now or Backups & Restore; Versions of this document shows snapshots."),
          ("Export your manuscript", "Manuscript > Compile Manuscript (F5) assembles your scenes; Export Plain Text is also available."))),
    Step("06  /  READY TO WRITE", "Your story starts here.",
         "There is no required workflow. Start a book or open one you already have. "
         "You can revisit this guide whenever you need it.",
         (("Find any command", "Help > Command Palette (Ctrl+Shift+P), or Help > Keyboard Shortcuts."),
          ("Keep NovelForge current", "Help > Check for Updates checks when you ask; Help > Startup Guide reopens this tour."))),
)


def needs_guide(preferences=settings) -> bool:
    """Unknown/malformed legacy values cannot crash the first launch."""
    value = preferences.get(GUIDE_KEY, 0)
    return not (type(value) is int and value >= GUIDE_VERSION)


def record_seen(preferences=settings) -> None:
    # Never overwrite a higher version saved by a future release.
    if needs_guide(preferences):
        preferences[GUIDE_KEY] = GUIDE_VERSION


def open_guide(app) -> None:
    """One non-blocking guide per app; replay is available even after Skip."""
    current = getattr(app, "startup_guide", None)
    if current is not None and current.winfo_exists():
        current.lift()
        current.focus_set()
        return
    app.startup_guide = StartupGuide(app)


class StartupGuide(tk.Toplevel):
    def __init__(self, app) -> None:
        super().__init__(app)
        self.withdraw()
        self.transient(app)
        self.title("Startup Guide · NovelForge")
        self.index = 0
        self.protocol("WM_DELETE_WINDOW", self.dismiss)
        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)
        t = styling.current_tokens()
        self.configure(background=t["panel"])

        # Consistent native buttons and theme-aware typography; the content
        # area scrolls if display scaling leaves less room than expected.
        header = ttk.Frame(self, padding=(24, 18, 24, 12))
        header.grid(row=0, column=0, sticky="ew")
        header.columnconfigure(1, weight=1)
        self._logo = styling.brand_image(self, max(24, int(34 * getattr(app, "ui_scale", 1.0))))
        if self._logo is not None:
            ttk.Label(header, image=self._logo).grid(row=0, column=0, rowspan=2, padx=(0, 12))
        ttk.Label(header, text="NOVELFORGE  /  STARTUP GUIDE", style="CardTitle.TLabel").grid(
            row=0, column=1, sticky="w")
        self.section = ttk.Label(header, style="Hint.TLabel")
        self.section.grid(row=1, column=1, sticky="w", pady=(3, 0))
        self.progress = ttk.Progressbar(header, maximum=len(STEPS), mode="determinate", length=92)
        self.progress.grid(row=0, column=2, rowspan=2, sticky="e", padx=(8, 0))

        body = ttk.Frame(self, padding=(24, 6, 14, 4))
        body.grid(row=1, column=0, sticky="nsew")
        body.rowconfigure(0, weight=1)
        body.columnconfigure(0, weight=1)
        self.text = tk.Text(body, wrap="word", borderwidth=0, highlightthickness=1,
                            highlightbackground=t["panel"], highlightcolor=t["accent"],
                            background=t["panel"], foreground=t["panel_fg"],
                            selectbackground=t["row_select"], selectforeground=t["panel_fg"],
                            font=(styling.UI_FONT, styling.LEAD), cursor="arrow", padx=2, pady=7,
                            takefocus=True, width=1, height=1)
        self.text.grid(row=0, column=0, sticky="nsew")
        scrollbar = ttk.Scrollbar(body, orient="vertical", command=self.text.yview)
        scrollbar.grid(row=0, column=1, sticky="ns")
        self.text.configure(yscrollcommand=scrollbar.set)
        self.text.tag_configure("title", font=(styling.UI_FONT, styling.DISPLAY, "bold"),
                                spacing3=12)
        self.text.tag_configure("lead", foreground=t["panel_fg"], spacing3=18)
        self.text.tag_configure("action", font=(styling.UI_FONT, styling.LEAD, "bold"),
                                spacing1=8, spacing3=4)
        self.text.tag_configure("detail", foreground=t["text_dim"], spacing3=10)

        footer = ttk.Frame(self, padding=(24, 12, 24, 17))
        footer.grid(row=2, column=0, sticky="ew")
        footer.columnconfigure(1, weight=1)
        self.skip_button = ttk.Button(footer, text="Skip", style="Quiet.TButton", command=self.dismiss)
        self.skip_button.grid(row=0, column=0, sticky="w")
        self.step_label = ttk.Label(footer, style="Hint.TLabel")
        self.step_label.grid(row=0, column=1)
        self.back_button = ttk.Button(footer, text="Previous", command=self.previous)
        self.back_button.grid(row=0, column=2, padx=(0, 8))
        self.next_button = ttk.Button(footer, text="Next", style="Accent.TButton", command=self.next)
        self.next_button.grid(row=0, column=3)
        self.bind("<Escape>", lambda _e: self._key(self.dismiss))
        self.bind("<Alt-Left>", lambda _e: self._key(self.previous))
        self.bind("<Alt-Right>", lambda _e: self._key(self.next))
        # The root registers global editor shortcuts. Consume them inside the
        # guide rather than accidentally editing the book behind a tour page.
        self.bind("<KeyPress>", self._protect_editor_shortcuts, add="+")
        self.render()
        center_window(self, 690, 480, min_width=455, min_height=340)
        self.deiconify()
        self.next_button.focus_set()

    @staticmethod
    def _key(action):
        action()
        return "break"

    @staticmethod
    def _protect_editor_shortcuts(event):
        # Keep normal text selection/copy and keyboard traversal, but prevent
        # App.bind_all shortcuts while the guide itself has keyboard focus.
        if event.keysym.startswith("F") and event.keysym[1:].isdigit():
            return "break"
        if event.state & 0x4 and event.keysym.lower() not in {"a", "c"}:
            return "break"
        return None

    def render(self) -> None:
        step = STEPS[self.index]
        self.section.configure(text=step.section)
        self.progress.configure(value=self.index + 1)
        self.step_label.configure(text=f"{self.index + 1} of {len(STEPS)}")
        self.text.configure(state="normal")
        self.text.delete("1.0", "end")
        self.text.insert("end", step.title + "\n", "title")
        self.text.insert("end", step.lead + "\n", "lead")
        for heading, detail in step.actions:
            self.text.insert("end", heading + "\n", "action")
            self.text.insert("end", detail + "\n", "detail")
        self.text.configure(state="disabled")
        self.text.yview_moveto(0)
        self.back_button.state(["disabled"] if self.index == 0 else ["!disabled"])
        self.next_button.configure(text="Start writing" if self.index == len(STEPS) - 1 else "Next")

    def previous(self) -> None:
        if self.index > 0:
            self.index -= 1
            self.render()

    def next(self) -> None:
        if self.index == len(STEPS) - 1:
            self.dismiss()
        else:
            self.index += 1
            self.render()

    def dismiss(self) -> None:
        record_seen()
        self.destroy()
