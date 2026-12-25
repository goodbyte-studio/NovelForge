"""Headless regression checks for the desktop interaction contracts."""
import unittest
from types import SimpleNamespace
from unittest.mock import Mock

from tests import require_isolation
require_isolation()
from novelforge.ui.app import App
from novelforge.config import DEFAULT_SETTINGS, THEMES
from novelforge.ui import styling


class WorkbenchSafety(unittest.TestCase):
    def test_dirty_scene_refuses_transition_after_failed_save(self):
        app = SimpleNamespace(_editor_dirty=True, save_editor=Mock(return_value=False),
                              commit_inspector=Mock(), status=Mock())
        self.assertFalse(App.commit_all(app))
        app.commit_inspector.assert_not_called()
        app.status.set_state.assert_called_once_with("dirty")

    def test_clean_scene_can_transition(self):
        app = SimpleNamespace(_editor_dirty=False, save_editor=Mock(),
                              commit_inspector=Mock(), status=Mock())
        self.assertTrue(App.commit_all(app))
        app.save_editor.assert_not_called()
        app.commit_inspector.assert_called_once_with(refresh=False)

    def test_failed_autosave_never_claims_success(self):
        app = SimpleNamespace(_editor_dirty=True, current_scene_id="scene-1",
                              save_editor=Mock(return_value=False), status=Mock())
        App._autosave(app)
        app.status.say.assert_not_called()
        self.assertIsNone(app._autosave_job)

    def test_failed_tree_switch_restores_previous_selection(self):
        app = SimpleNamespace(selection_kind="scene", selection_id="old",
                              _selected_key=lambda: ("scene", "new"),
                              commit_all=Mock(return_value=False),
                              tree=Mock(), render_selection=Mock())
        App.on_tree_select(app)
        app.tree.selection_set.assert_called_once_with("scene:old")
        app.render_selection.assert_not_called()
        self.assertEqual(app.selection_id,"old")

    def test_new_default_is_neutral_readable_and_old_themes_preserved(self):
        self.assertEqual(DEFAULT_SETTINGS["theme"],"monochrome")
        tokens=styling.tokens(THEMES["monochrome"])
        self.assertTrue(tokens["monochrome"])
        self.assertGreaterEqual(styling.contrast(tokens["text_dim"],tokens["panel"]),4.5)
        self.assertTrue({"warm","premium","dark","light"}.issubset(THEMES))

    def test_focus_restores_independent_panes(self):
        app=SimpleNamespace(_distraction_free=False,_binder_visible=True,
                            _inspector_visible=False,_set_side_panes=Mock(),
                            toolbar=Mock(),status=Mock(),current_scene_id="",
                            editor=Mock())
        App.cmd_toggle_distraction_free(app)
        app._set_side_panes.assert_called_with(False,False)
        App.cmd_toggle_distraction_free(app)
        app._set_side_panes.assert_called_with(True,False)


    def test_toolbar_returns_labels_when_width_becomes_available(self):
        # Exercise both sides of the width threshold independent of a hosted
        # runner's physical display; the native GUI suite verifies actual fit.
        button=Mock()
        toolbar=Mock()
        toolbar.winfo_width.return_value=700
        app=SimpleNamespace(_toolbar_fit_job=None,_toolbar_full_width=1050,
                            icons=SimpleNamespace(available=True),toolbar=toolbar,
                            _toolbar_compact=False,_toolbar_buttons=[(button,"save","Save")],
                            _toolbar_label_widths={"Save": 31})
        App._apply_toolbar_fit(app)
        self.assertTrue(app._toolbar_compact)
        button.configure.assert_called_with(text="", compound="image")
        toolbar.winfo_width.return_value=1300
        App._apply_toolbar_fit(app)
        self.assertFalse(app._toolbar_compact)
        button.configure.assert_called_with(text="Save", compound="left")


    def test_workspace_compact_breakpoint_scales_with_display(self):
        app=SimpleNamespace(panes=Mock(),ui_scale=1.0)
        for width in (900,1024):
            app.panes.winfo_width.return_value=width
            self.assertTrue(App._workspace_is_compact(app))
        app.panes.winfo_width.return_value=1340
        self.assertFalse(App._workspace_is_compact(app))
        app.ui_scale=1.25
        self.assertTrue(App._workspace_is_compact(app))
