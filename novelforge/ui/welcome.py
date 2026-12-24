"""
The first-run screen.

Shown only when there is no novel to open - a fresh install - so it has one job:
make the first two minutes obvious. What this is, the two things you can do,
and a one-line tour of what is inside. It lies over the three panes rather than
replacing them, so the moment a novel opens the normal window is already
underneath.
"""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from .. import APP_NAME, APP_VERSION
from . import styling

CARDS = [
    ("01  Write", "Chapters, scenes, autosave and writing feedback."),
    ("02  Plan", "Outline, corkboard, timeline and story graph."),
    ("03  Build", "World maps, research and Word manuscript exports."),
]


class WelcomeView(ttk.Frame):
    def __init__(self, app) -> None:
        super().__init__(app)
        self.app = app
        from .widgets import ScrollFrame

        # The first screen must remain usable at a small logical viewport.
        # A scrollable body avoids hiding the onboarding actions or footer at
        # high Windows scaling, rather than centring an oversized fixed block.
        self.scroll = ScrollFrame(self)
        self.scroll.pack(fill="both", expand=True)
        body = self.scroll.body
        body.columnconfigure(0, weight=1)
        self.column = ttk.Frame(body, padding=(24, 26))
        self.column.grid(row=0, column=0)
        self.column.columnconfigure(0, weight=1)

        brand = ttk.Frame(self.column)
        brand.grid(row=0, column=0, sticky="w", pady=(0, 18))
        self._logo = styling.brand_image(app, int(36 * getattr(app, "ui_scale", 1.0)))
        if self._logo is not None:
            ttk.Label(brand, image=self._logo).grid(row=0, column=0, padx=(0, 10))
        ttk.Label(brand, text=APP_NAME, style="Brand.TLabel").grid(row=0, column=1)

        self.hero = ttk.Label(self.column, text="Your next novel starts here.",
                              style="Hero.TLabel", justify="left", wraplength=540)
        self.hero.grid(row=1, column=0, sticky="w")
        self.intro = ttk.Label(
            self.column, style="Lead.TLabel", justify="left", wraplength=540,
            text="A private writing workspace. Write, plan and build your world in "
                 "real Word documents stored on this computer. No account required.",
        )
        self.intro.grid(row=2, column=0, sticky="w", pady=(8, 20))

        actions = ttk.Frame(self.column)
        actions.grid(row=3, column=0, sticky="w", pady=(0, 22))
        self.new_button = ttk.Button(actions, text="Start a new novel", style="Accent.TButton",
                                     command=app.cmd_new_project, width=0)
        self.open_button = ttk.Button(actions, text="Open existing novel",
                                      command=app.cmd_open_project, width=0)
        self.new_button.grid(row=0, column=0, sticky="w", padx=(0, 8))
        self.open_button.grid(row=0, column=1, sticky="w")

        ttk.Separator(self.column).grid(row=4, column=0, sticky="ew", pady=(0, 14))
        ttk.Label(self.column, text="THE WORKSPACE", style="Section.TLabel").grid(
            row=5, column=0, sticky="w", pady=(0, 10))
        self.features = ttk.Frame(self.column)
        self.features.grid(row=6, column=0, sticky="ew")
        self.feature_rows = []
        self.feature_text = []
        for index, (title, text) in enumerate(CARDS):
            feature = ttk.Frame(self.features)
            feature.grid(row=0, column=index, sticky="nsew", padx=(0, 16))
            self.features.columnconfigure(index, weight=1, uniform="feature")
            ttk.Label(feature, text=title, style="Project.TLabel").grid(
                row=0, column=0, sticky="w")
            description = ttk.Label(feature, text=text, style="Hint.TLabel",
                                    justify="left", wraplength=172)
            description.grid(row=1, column=0, sticky="w", pady=(6, 0))
            self.feature_rows.append(feature)
            self.feature_text.append(description)

        self.footer = ttk.Label(
            self.column, style="Hint.TLabel", justify="left", wraplength=540,
            text=f"Find any command with Ctrl+Shift+P  ·  {APP_NAME} {APP_VERSION}",
        )
        self.footer.grid(row=7, column=0, sticky="w", pady=(22, 0))
        self.scroll.canvas.bind("<Configure>", self._fit, add="+")

    def _fit(self, event=None) -> None:
        width = event.width if event else self.scroll.canvas.winfo_width()
        if width <= 1:
            return
        # At compact logical widths a three-column feature row becomes three
        # short, fully readable rows. The primary actions always stay first.
        available = max(220, width - 60)
        self.hero.configure(wraplength=min(540, available))
        self.intro.configure(wraplength=min(540, available))
        self.footer.configure(wraplength=min(540, available))
        compact = available < int(560 * getattr(self.app, "ui_scale", 1.0))
        for index in range(3):
            self.features.columnconfigure(index, weight=1 if not compact or index == 0 else 0,
                                          uniform="" if compact else "feature")
        for index, (row, text) in enumerate(zip(self.feature_rows, self.feature_text)):
            if compact:
                row.grid(row=index, column=0, sticky="ew", padx=0, pady=(0, 10))
                text.configure(wraplength=min(540, available))
            else:
                row.grid(row=0, column=index, sticky="nsew", padx=(0, 16))
                text.configure(wraplength=min(175, available // 3 - 16))
        if available < self.new_button.winfo_reqwidth() + self.open_button.winfo_reqwidth() + 8:
            self.open_button.grid(row=1, column=0, sticky="w", pady=(8, 0))
        else:
            self.open_button.grid(row=0, column=1, sticky="w", pady=0)

    def show(self) -> None:
        self.place(in_=self.app.panes, x=0, y=0, relwidth=1, relheight=1)
        self.lift()

    def hide(self) -> None:
        self.place_forget()
