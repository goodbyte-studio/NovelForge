"""Search identity and accessibility regression tests on synthetic novels."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tests import require_isolation
require_isolation()

from novelforge import docxio
from novelforge.model import Chapter, Note, ProjectData, Scene
from novelforge.project import Project


class SearchIdentityTests(unittest.TestCase):
    def test_duplicate_scene_titles_have_distinct_ids_and_context(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name in ("a", "b"):
                docxio.write_prose(root / f"{name}.docx", "Opening", "needle in prose")
            p = Project(root, ProjectData(
                title="Synthetic",
                chapters=[Chapter(id="chapter-a", title="One", order=0),
                          Chapter(id="chapter-b", title="Two", order=1)],
                scenes=[Scene(id="scene-a", title="Opening", chapter_id="chapter-a", docx="a.docx"),
                        Scene(id="scene-b", title="Opening", chapter_id="chapter-b", docx="b.docx")]))
            hits = p.search_hits("needle")
            self.assertEqual([hit.binder_id for hit in hits], ["scene:scene-a", "scene:scene-b"])
            self.assertEqual([hit.context for hit in hits], ["One · 1", "Two · 1"])
            self.assertEqual(p.search("needle"), [(hit.kind, hit.name, hit.snippet) for hit in hits])
            self.assertEqual(len(p.search_hits("needle", limit=1)), 1)
            self.assertEqual(p.search_hits("needle", limit=0), [])

    def test_note_title_only_matches_with_nonempty_body_have_a_snippet(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            docxio.write_prose(root / "notes.docx", "Harbour dossier", "Unrelated text")
            p = Project(root, ProjectData(title="Synthetic",
                notes=[Note(id="note-a", title="Harbour dossier", docx="notes.docx")]))
            hit, = p.search_hits("Harbour")
            self.assertEqual(hit.binder_id, "note:note-a")
            self.assertIn("Harbour", hit.snippet)


class NativeSearchNavigationTests(unittest.TestCase):
    def setUp(self):
        from tests.gui_support import Sandbox
        self.box = Sandbox(with_novel=True, name="nav-" + self._testMethodName.split("_")[1]).start()
        self.addCleanup(self.box.stop)
        self.app = self.box.app

    def open_find(self):
        from novelforge.ui.dialogs import SearchWindow
        self.app.cmd_search()
        self.box.pump(.15)
        return next(w for w in self.box.toplevels() if isinstance(w, SearchWindow))

    def test_open_second_duplicate_scene_by_id_and_show_real_destination(self):
        first, second = self.app.project.data.scenes[:2]
        first.title = second.title = "Duplicate UI Test Title"
        first.synopsis = second.synopsis = "synthetic identity needle"
        self.app.project.mark_dirty()
        self.app.project.save()
        self.app.refresh_tree()
        win = self.open_find()
        self.assertEqual(str(win.open_button.cget("state")), "disabled")
        win.query.set("synthetic identity needle")
        win.run()
        self.box.pump(.1)
        self.assertEqual(set(win.tree.get_children()), {f"scene:{first.id}", f"scene:{second.id}"})
        self.assertEqual(str(win.open_button.cget("state")), "normal")
        win.tree.selection_set(f"scene:{second.id}")
        self.box.pump(.05)
        win.open_button.invoke()
        self.box.pump(.2)
        self.assertFalse(win.winfo_exists())
        self.assertEqual(self.app.current_scene_id, second.id)
        self.assertEqual(self.app.tree.selection(), (f"scene:{second.id}",))
        self.assertEqual(self.box.errors, [])

    def test_modeless_search_from_another_novel_does_not_route(self):
        scene = self.app.project.data.scenes[0]
        scene.synopsis = "synthetic stale target marker"
        self.app.project.mark_dirty()
        self.app.project.save()
        win = self.open_find()
        win.query.set("synthetic stale target marker")
        win.run()
        original_project = self.app.project
        before = self.app.tree.selection()
        # Modeless window still references the old object, while the app now
        # has a separately opened project object (even same names/IDs).
        self.app.project = Project.open(original_project.root)
        try:
            win.open_button.invoke()
            self.assertTrue(win.winfo_exists())
            self.assertEqual(self.app.tree.selection(), before)
            self.assertIn("no longer available", win.summary.cget("text"))
        finally:
            self.app.project = original_project
            win.destroy()

    def test_menu_strip_keyboard_focus_and_toolbar_focus_help(self):
        import tkinter as tk
        controls = [w for w in self.app.menu_strip.winfo_children() if isinstance(w, tk.Menubutton)]
        self.assertEqual([w.cget("text") for w in controls],
                         ["File", "Add", "Edit", "Manuscript", "Tools", "Planning", "View", "Help"])
        self.assertTrue(all(str(w.cget("takefocus")) == "1" for w in controls))
        self.assertTrue(all(int(w.cget("highlightthickness")) >= 1 for w in controls))
        controls[0].focus_force()
        self.box.pump(.1)
        self.assertEqual(self.app.focus_get(), controls[0])
        self.assertEqual(controls[0].tk_focusNext(), controls[1])
        toolbar = self.app._toolbar_buttons[0][0]
        self.assertTrue(toolbar.bind("<FocusIn>"))
        self.assertTrue(toolbar.bind("<FocusOut>"))
        self.assertEqual(self.box.errors, [])


if __name__ == "__main__":
    unittest.main()
