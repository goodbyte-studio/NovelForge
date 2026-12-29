"""
The Map Maker window: does it fit, and does every control in it work?

`test_maps.py` covers the engine without a window. This opens the real editor in
the sandbox (a throwaway novel and settings, native dialogs stubbed) and uses it.
"""

import sys
import unittest

from tests import require_isolation

require_isolation()

from tests.gui_support import Sandbox  # noqa: E402
from tests.test_gui_walk import Walker, descendants  # noqa: E402
from tools.uishots.clipping import clipped_content  # noqa: E402


@unittest.skipUnless(sys.platform == "win32", "NovelForge is Windows-only")
class MapMaker(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from novelforge import mapgen
        from novelforge.ui.mapeditor import MapEditor

        cls.box = Sandbox(title="Map Test Novel", name="maptest").start()
        cls.app = cls.box.app
        cls.editor = MapEditor(cls.app, cls.app.project)
        cls.box.pump(0.6)
        cls.editor.gm = mapgen.generate(mapgen.preset("Classic fantasy world", 7))
        cls.editor.map_file = None
        cls.editor._after_load()
        cls.box.pump(0.6)

    @classmethod
    def tearDownClass(cls):
        try:
            if cls.editor.winfo_exists():
                cls.editor.destroy()
        finally:
            cls.box.stop()

    def test_failed_rename_and_delete_keep_the_current_map(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from unittest.mock import patch
        from novelforge import mapmaker as mm
        from novelforge.ui.mapeditor import settings

        ed = self.editor
        prior_folder, prior_map, prior_file, prior_dirty = ed.folder, ed.gm, ed.map_file, ed.dirty
        previous_prompt = settings["map_prompt_on_close"]
        try:
            with TemporaryDirectory() as temp:
                ed.folder = Path(temp)
                ed.gm = mm.GameMap(name="Original map")
                ed.map_file = None
                ed.dirty = True
                self.assertTrue(ed.cmd_save())
                original = ed.map_file
                saved = original.read_bytes()
                ed.gm.name = "New title"
                ed.dirty = True
                with patch.object(mm, "write_json_atomic", side_effect=OSError("fixture")):
                    with patch("novelforge.ui.mapeditor.messagebox.showerror"):
                        settings["map_prompt_on_close"] = True
                        with patch("novelforge.ui.mapeditor.messagebox.askyesnocancel", return_value=True):
                            self.assertFalse(ed._confirm_discard())
                self.assertTrue(ed.dirty)
                self.assertEqual(original.read_bytes(), saved)
                self.assertEqual(ed.map_file, original)
                self.assertTrue(ed.cmd_save())
                self.assertEqual(ed.map_file, original)
                self.assertEqual(mm.load_map(original).name, "New title")
                with patch.object(mm, "delete_map", return_value=False):
                    with patch("novelforge.ui.mapeditor.messagebox.askyesno", return_value=True):
                        with patch("novelforge.ui.mapeditor.messagebox.showerror") as error:
                            ed.cmd_delete_map()
                            error.assert_called_once()
                self.assertEqual(ed.map_file, original)
                self.assertIsNotNone(ed.gm)
                self.assertTrue(original.exists())
        finally:
            settings["map_prompt_on_close"] = previous_prompt
            ed.folder, ed.gm, ed.map_file, ed.dirty = prior_folder, prior_map, prior_file, prior_dirty
            ed._after_load()

    # ------------------------------------------------------------------
    def test_it_fits_its_window_in_every_theme(self):
        ed, box = self.editor, self.box
        problems = {}
        for theme in ("premium", "warm", "light", "dark"):
            self.app.cmd_theme(theme)
            box.pump(0.5)
            found = clipped_content(ed)
            if found:
                problems[theme] = found[:4]
        self.app.cmd_theme("warm")
        box.pump(0.3)
        self.assertEqual(problems, {})
        self.assertEqual(box.errors, [])

    def test_every_tool_on_the_rail_can_be_chosen(self):
        from novelforge.ui.mapeditor import TOOLS

        ed = self.editor
        chosen = []
        for button, icon in ed._rail_buttons:
            self.assertIsNotNone(ed.icons.get(icon, "#ffffff"), f"no icon for {icon}")
            self.assertFalse(button.instate(("disabled",)), f"disabled rail icon: {icon}")
            self.assertTrue(bool(int(button.cget("takefocus"))), f"keyboard inaccessible: {icon}")
            self.assertIs(ed.tool._tk, ed.tk, "Tool state belongs to the wrong Tk interpreter")
            button.invoke()
            self.box.pump(0.05)
            key = str(button.cget("value"))
            chosen.append(key)
            self.assertEqual(ed.tool.get(), key, f"rail selection {key}; state={button.state()}")
            self.assertEqual(str(ed.tk.globalgetvar(str(ed.tool))),key)
            self.assertTrue(button.instate(("selected",)), f"rail icon {key} did not tint as selected")
            label = next(l for k, l, _h in TOOLS if k == key)
            self.assertEqual(ed.tool_name.cget("text"), label)
            self.assertTrue(ed.tool_hint.cget("text"))
        self.assertEqual(chosen, [k for k, _l, _h in TOOLS])
        ed._choose_tool("select")

    def test_both_dropdowns_open_and_every_item_in_them_works(self):
        ed, box = self.editor, self.box
        walker = Walker(box)
        for name, menu in (("Export", ed.export_menu), ("More", ed.more_menu)):
            self.assertFalse(menu.is_open)
            menu.open()
            box.pump(0.15)
            self.assertTrue(menu.is_open, f"{name} did not open")
            menu.close()
            for label, _command in menu.items:
                if label == "-":
                    continue
                menu.open()
                box.pump(0.15)
                button = next(w for w in descendants(menu.popup)
                              if w.winfo_class() == "TButton"
                              and str(w.cget("text")) == label)
                walker.run(f"{name} > {label}", button.invoke, settle=0.4)
                self.assertFalse(menu.is_open, f"choosing {label!r} left the list open")
        self.assertEqual(walker.problems, [])

    def test_a_dropdown_closes_on_escape_and_when_toggled(self):
        ed, box = self.editor, self.box
        menu = ed.export_menu
        menu.toggle()
        box.pump(0.1)
        self.assertTrue(menu.is_open)
        menu.popup.event_generate("<Escape>")
        box.pump(0.1)
        self.assertFalse(menu.is_open)
        menu.toggle()
        menu.toggle()
        box.pump(0.1)
        self.assertFalse(menu.is_open)

    def test_zooming_shows_at_once_and_redraws_only_when_it_settles(self):
        ed, box = self.editor, self.box
        ed.cmd_zoom_fit()
        box.pump(0.3)
        calls = []
        real = ed.redraw
        ed.redraw = lambda: (calls.append(1), real())[1]
        try:
            start = ed.zoom
            left, _top, right, _bottom = ed.canvas.bbox("all")
            for _ in range(6):
                ed._zoom_by(1.15)
            self.assertGreater(ed.zoom, start * 1.5)
            self.assertEqual(calls, [], "every wheel tick rebuilt the whole map")
            # ...and yet the picture is already bigger: the items on screen are
            # scaled at once, not left as they were until the redraw arrives.
            now = ed.canvas.bbox("all")
            self.assertGreater((now[2] - now[0]) / float(right - left), 1.8,
                               "zooming did nothing on screen until the redraw")
            box.pump(0.6)
            self.assertEqual(len(calls), 1, "the settled zoom should redraw exactly once")
        finally:
            ed.redraw = real
        ed.cmd_zoom_fit()
        box.pump(0.3)

    def test_redrawing_does_not_rebuild_the_map(self):
        from novelforge import mapmaker as mm

        ed = self.editor
        ed.redraw()                                    # warm the cache
        real, calls = mm._build_primitives, []
        mm._build_primitives = lambda *a, **k: (calls.append(1), real(*a, **k))[1]
        try:
            for _ in range(3):
                ed.redraw()
        finally:
            mm._build_primitives = real
        self.assertEqual(calls, [], "a redraw with nothing changed rebuilt the display list")

    def test_surprise_me_builds_a_world_that_fills_the_window(self):
        ed, box = self.editor, self.box
        ed.cmd_surprise()
        box.pump(0.6)
        self.assertTrue(any(s.kind == "land" for s in ed.gm.shapes))
        self.assertTrue(ed._auto_fit)
        # A fixed zoom assumes a desktop size; the hosted runner has 1024x768.
        # Verify the actual fitted map is fully visible, centered, and fills
        # at least one canvas dimension instead of showing as a thumbnail.
        width, height = ed.canvas.winfo_width(), ed.canvas.winfo_height()
        self.assertGreater(width, 200)
        self.assertGreater(height, 200)
        map_width, map_height = ed.gm.width * ed.zoom, ed.gm.height * ed.zoom
        self.assertLessEqual(map_width, width + 1)
        self.assertLessEqual(map_height, height + 1)
        self.assertGreater(max(map_width / width, map_height / height), 0.85)
        self.assertAlmostEqual(ed.offset_x, (width - map_width) / 2, delta=2)
        self.assertAlmostEqual(ed.offset_y, (height - map_height) / 2, delta=2)
        self.assertGreater(len(ed.canvas.find_all()), 200)
        self.assertEqual(box.errors, [])

    def test_drawing_a_shape_and_undoing_it(self):
        ed = self.editor
        before = len(ed.gm.shapes)
        ed.terrain_kind.set("forest")
        ed._commit_shape([(200, 200), (500, 200), (500, 420), (200, 420)])
        self.assertEqual(len(ed.gm.shapes), before + 1)
        self.assertEqual(ed.gm.shapes[-1].kind, "forest")
        ed.cmd_undo()
        self.assertEqual(len(ed.gm.shapes), before)

    def test_an_empty_map_says_how_to_begin(self):
        from novelforge import mapmaker as mm

        ed, box = self.editor, self.box
        kept = (ed.gm, ed.map_file)
        try:
            ed.gm, ed.map_file = mm.GameMap(name="Blank"), None
            ed._after_load()
            box.pump(0.4)
            words = [ed.canvas.itemcget(i, "text").lower()
                     for i in ed.canvas.find_all() if ed.canvas.type(i) == "text"]
            self.assertTrue(any("empty map" in w for w in words), words)
        finally:
            ed.gm, ed.map_file = kept
            ed._after_load()
            box.pump(0.3)


if __name__ == "__main__":
    unittest.main()


class PortableMapRail(unittest.TestCase):
    """Actual toolkit controls must select the exact mode on every desktop."""
    def test_map_rail_dispatches_requested_mode(self):
        from novelforge.ui.mapeditor import MapEditor, TOOLS
        box = Sandbox(title="Portable Map Rail", name="maprail-portable").start()
        self.addCleanup(box.stop)
        editor = MapEditor(box.app, box.app.project)
        self.addCleanup(lambda: editor.destroy() if editor.winfo_exists() else None)
        box.pump(.35)
        for (button, _icon), (key, label, hint) in zip(editor._rail_buttons, TOOLS, strict=True):
            self.assertIs(editor.tool._tk,editor.tk)
            self.assertFalse(button.instate(("disabled",)))
            button.invoke()
            box.pump(.06)
            self.assertEqual(editor.tool.get(),key)
            self.assertTrue(button.instate(("selected",)))
            self.assertEqual(str(editor.tool_name.cget("text")),label)
            self.assertEqual(str(editor.tool_hint.cget("text")),hint)
        self.assertFalse(box.errors)
