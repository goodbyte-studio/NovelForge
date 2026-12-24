"""Menu information architecture: preserve reachability and conventional groups."""
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from tests import require_isolation

require_isolation()

from novelforge.ui import app as app_module


class RecordingMenu:
    """Record actual menu construction in headless CI, independent of pixels."""

    def __init__(self, parent, **kwargs):
        self.entries = []

    def add_command(self, **kwargs):
        self.entries.append(("command", kwargs))

    def add_checkbutton(self, **kwargs):
        self.entries.append(("checkbutton", kwargs))

    def add_cascade(self, **kwargs):
        self.entries.append(("cascade", kwargs))

    def add_separator(self):
        self.entries.append(("separator", {}))


class MenuLayoutTests(unittest.TestCase):
    def setUp(self):
        fake = Mock()
        with patch.object(app_module.tk, "Menu", RecordingMenu), patch.object(
            app_module.tk, "BooleanVar", lambda **kw: SimpleNamespace(**kw)
        ):
            app_module.App._build_menu(fake)
        self.menu = dict((e["label"], e["menu"]) for _, e in fake.menubar.entries)

    def labels(self, menu):
        return [entry["label"] for kind, entry in self.menu[menu].entries
                if kind != "separator"]

    def test_navigation_order_and_expected_destinations(self):
        self.assertEqual(list(self.menu), [
            "File", "Add", "Edit", "Manuscript", "Tools", "Planning", "View", "Help"
        ])
        self.assertIn("Open Project Trash", self.labels("File"))
        self.assertEqual(self.labels("Edit"), [
            "Undo", "Redo", "Find in Project...", "Find and Replace..."
        ])
        self.assertEqual(self.labels("Manuscript")[:2], [
            "Drafts of This Scene...", "Import Loose .docx Files"
        ])
        self.assertIn("Sweep [Fix Later] Tags", self.labels("Tools"))
        self.assertEqual(self.labels("Planning")[:4], [
            "Outline & Beats...", "Story Structure", "Corkboard...", "Idea Inbox..."
        ])
        self.assertEqual(self.labels("View")[:2], ["Toggle Binder", "Toggle Inspector"])
        self.assertEqual(self.labels("Help")[-1], "About NovelForge")

    def test_separator_groups_and_keyboard_shortcuts(self):
        pairs = []
        for menu in self.menu.values():
            kinds = [kind for kind, _ in menu.entries]
            self.assertNotEqual(kinds[0], "separator")
            self.assertNotEqual(kinds[-1], "separator")
            self.assertNotIn(("separator", "separator"), list(zip(kinds, kinds[1:])))
            pairs.extend((e.get("accelerator"), e.get("label"))
                         for _, e in menu.entries if e.get("accelerator"))
        shortcuts = dict(pairs)
        self.assertEqual(len(pairs), len(shortcuts))
        for key, label in {
            "Ctrl+Z":"Undo", "Ctrl+Y":"Redo", "Ctrl+F":"Find in Project...",
            "Ctrl+H":"Find and Replace...", "F5":"Compile Manuscript...",
            "F7":"Diagnose This Scene", "Ctrl+L":"Outline & Beats...",
            "Ctrl+K":"Corkboard...", "Ctrl+G":"Story Graph...", "F12":"Distraction Free (hide side panes)",
        }.items():
            self.assertEqual(shortcuts[key], label)

    def test_all_recorded_actions_are_callable(self):
        def walk(menu):
            for kind, e in menu.entries:
                if kind == "cascade":
                    yield from walk(e["menu"])
                elif kind != "separator":
                    yield e
        actions = [entry for menu in self.menu.values() for entry in walk(menu)]
        # New commands (e.g. updater) can grow this set, not silently remove it.
        self.assertGreaterEqual(len(actions), 90)
        self.assertTrue(all(callable(e.get("command")) for e in actions))


class NativeMenuTests(unittest.TestCase):
    """Real Tk menu and About header when a display is present."""

    def test_palette_and_about_credit(self):
        from tests.gui_support import Sandbox
        from novelforge.ui import palette
        import tkinter as tk
        from tkinter import ttk

        box = Sandbox(with_novel=True, name="menu-layout").start()
        try:
            app = box.app
            entries = {e.path: e for e in palette.collect(app.menubar)}
            sep = palette.SEPARATOR
            self.assertIn(sep.join(("File", "Open Project Trash")), entries)
            self.assertEqual(entries[sep.join(("Planning", "Outline & Beats..."))].accelerator, "Ctrl+L")
            self.assertIn(sep.join(("Tools", "Sweep [Fix Later] Tags")), entries)
            with patch.object(app_module.dialogs, "ReportWindow") as report:
                app.cmd_about()
                header = report.call_args.kwargs["header"]
                frame = ttk.Frame(app)
                try:
                    header(frame)
                    texts = {w.cget("text") for w in frame.winfo_children()
                             if isinstance(w, ttk.Label)}
                    self.assertIn("NovelForge", texts)
                    self.assertIn("By Goodbyte Studios", texts)
                finally:
                    frame.destroy()
        finally:
            box.stop()


if __name__ == "__main__":
    unittest.main()
